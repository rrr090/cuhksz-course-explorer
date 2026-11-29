"""SIS Class Search: which classes run in a term (sections, times, rooms, instructors).

Three commands, all resumable, all keep the raw HTML (parser fixes never need VPN):

* ``record``  You click through one search by hand; every page state is saved to
              raw/sis/classes/_record/. This shows the real page structure.
* ``crawl``   Automatic: for each term and subject, search with "open classes only"
              off and save the result pages to raw/sis/classes/<term>/.
* ``parse``   Offline: result pages -> data/sis/<snapshot>/classes.json.

Elements are found by PeopleSoft id *prefix* (the numeric suffixes differ between
installations). Standard Campus Solutions ids used:
    CLASS_SRCH_WRK2_STRM$...              term dropdown
    SSR_CLSRCH_WRK_SUBJECT_SRCH$...       subject dropdown
    SSR_CLSRCH_WRK_ACAD_CAREER$...        career dropdown
    SSR_CLSRCH_WRK_SSR_OPEN_ONLY$...      "show open classes only" checkbox
    SSR_CLSRCH_WRK_CATALOG_NBR$... / SSR_CLSRCH_WRK_SSR_EXACT_MATCH1$...  course number + operator
    CLASS_SRCH_WRK2_SSR_PB_CLASS_SRCH     Search
    CLASS_SRCH_WRK2_SSR_PB_MODIFY         Modify Search (back to the form)
    DERIVED_CLSRCH_DESCR200$i             course header in the results ("AIE 1001 - ...")
    MTG_CLASS_NBR$j MTG_CLASSNAME$j MTG_DAYTIME$j MTG_ROOM$j MTG_INSTR$j MTG_TOPIC$j  section rows
"""
from __future__ import annotations

import json
import re
import threading
import time
from datetime import datetime
from pathlib import Path

from bs4 import BeautifulSoup

from cuhksz_courses.sis import BASE, LOGIN_URL, PROFILE_DIR, ROOT, AuthError, PSMessage, launch, redact

CLASSES_DIR = ROOT / "raw" / "sis" / "classes"
RECORD_DIR = CLASSES_DIR / "_record"
# Where Class Search usually lives in PeopleSoft (student self service, then the guest version).
SEARCH_URLS = [
    f"{BASE}/psp/csprd/EMPLOYEE/HRMS/c/SA_LEARNER_SERVICES.CLASS_SEARCH.GBL",
    f"{BASE}/psp/csprd/EMPLOYEE/HRMS/c/COMMUNITY_ACCESS.CLASS_SEARCH.GBL",
    f"{BASE}/psp/csprd/EMPLOYEE/SA/c/SA_LEARNER_SERVICES.CLASS_SEARCH.GBL",
]
P_TERM = "CLASS_SRCH_WRK2_STRM"
P_SUBJECT = "SSR_CLSRCH_WRK_SUBJECT"  # a dropdown (..._SUBJECT_SRCH$n) on most sites, a text box with a lookup on others
P_CAREER = "SSR_CLSRCH_WRK_ACAD_CAREER"
P_OPEN = "SSR_CLSRCH_WRK_SSR_OPEN_ONLY"
P_NBR = "SSR_CLSRCH_WRK_CATALOG_NBR"
P_NBR_OP = "SSR_CLSRCH_WRK_SSR_EXACT_MATCH1"
SEARCH = "CLASS_SRCH_WRK2_SSR_PB_CLASS_SRCH"
MODIFY = "CLASS_SRCH_WRK2_SSR_PB_MODIFY"
TOO_MANY = re.compile(r"exceed(s)? the maximum|maximum limit|too many", re.I)
NO_RESULTS = re.compile(r"no results|returns no|no classes found", re.I)
INVALID = re.compile(r"invalid value|not valid|does not exist", re.I)  # a typed subject SIS does not know


def safe(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", text).strip("_")


# ---------------------------------------------------------------- parsing (pure)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\xa0", " ")).strip()


def _cell(el) -> str:
    return _clean(el.get_text(" ")) if el is not None else ""


def page_kind(html: str) -> str:
    if re.search(rf'id="{SEARCH}"', html) and re.search(rf'id="{P_TERM}[^"]*"', html):
        return "form"
    if 'id="DERIVED_CLSRCH_DESCR200$' in html or 'id="MTG_CLASS_NBR$' in html:
        return "results"
    return "other"


def form_options(html: str, prefix: str) -> list[dict]:
    """Options of the first <select> whose id starts with ``prefix``: [{value, label, selected}]."""
    soup = BeautifulSoup(html, "html.parser")
    sel = soup.find("select", id=re.compile("^" + re.escape(prefix)))
    if not sel:
        return []
    return [{"value": o.get("value", ""), "label": _clean(o.get_text()), "selected": o.has_attr("selected")}
            for o in sel.find_all("option") if o.get("value", "").strip()]


def catalog_subjects(root: Path = ROOT) -> list[str]:
    """Subject codes from the newest SIS catalogue snapshot (for a form whose subject field is a text box)."""
    snaps = sorted((root / "data" / "sis").glob("*/catalog.json"))
    if not snaps:
        return []
    courses = json.loads(snaps[-1].read_text(encoding="utf-8")).get("courses", {})
    codes = courses.keys() if isinstance(courses, dict) else [c.get("code", "") for c in courses]
    return sorted({m.group(0) for c in codes if (m := re.match(r"[A-Z]{2,5}", c))})


def form_subjects(html: str, fallback: list[str]) -> tuple[str, list[dict]]:
    """How the form takes a subject: ("select", its options), ("text", the fallback codes) or ("none", [])."""
    opts = form_options(html, P_SUBJECT)
    if opts:
        return "select", opts
    soup = BeautifulSoup(html, "html.parser")
    box = soup.find("input", id=re.compile("^" + re.escape(P_SUBJECT)))
    if box is not None and (box.get("type") or "text").lower() == "text":
        return "text", [{"value": c, "label": c, "selected": False} for c in fallback]
    return "none", []


def pick_terms(options: list[dict], wanted: list[str] | None) -> tuple[list[dict], str]:
    """Terms to crawl. An exact label or code wins; a partial label must match exactly one term."""
    if not wanted:
        return [], "say which term, e.g. --terms \"2026-27 Term 2\""
    chosen: list[dict] = []
    for w in wanted:
        key = w.strip().lower()
        exact = [o for o in options if key in (o["value"].lower(), o["label"].lower())]
        loose = exact or [o for o in options if key in o["label"].lower()]
        if not loose:
            return [], f'"{w}" matches no term'
        if len(loose) > 1:
            return [], f'"{w}" matches {len(loose)} terms ({", ".join(o["label"] for o in loose[:4])}{", ..." if len(loose) > 4 else ""}); give the full label, e.g. "{loose[-1]["label"]}"'
        chosen += [o for o in loose if o not in chosen]
    return chosen, ""


HEADER_RE = re.compile(r"^\s*([A-Z]{2,5})\s+(\d{4}[A-Z]{0,2})\s*-\s*(.*)$")


def parse_results(html: str) -> list[dict]:
    """One row per class section, each tagged with the course header above it."""
    soup = BeautifulSoup(html, "html.parser")
    rows, course = [], {}
    pat = re.compile(r"^(DERIVED_CLSRCH_DESCR200|MTG_CLASS_NBR)\$(\d+)$")
    for el in soup.find_all(id=pat):
        kind, n = pat.match(el["id"]).groups()
        if kind == "DERIVED_CLSRCH_DESCR200":
            m = HEADER_RE.match(_cell(el))
            course = {"subject": m.group(1), "nbr": m.group(2), "title": m.group(3).strip()} if m else {"raw_header": _cell(el)}
            continue
        get = lambda name: _cell(soup.find(id=f"{name}${n}"))  # noqa: E731
        status_el = soup.find(id=f"win0divDERIVED_CLSRCH_SSR_STATUS_LONG${n}")
        img = status_el.find("img") if status_el else None
        section = get("MTG_CLASSNAME")
        rows.append({
            **course,
            "code": f"{course.get('subject', '')}{course.get('nbr', '')}",
            "class_nbr": _cell(el),
            "section": section,
            "component": (re.search(r"-([A-Z]{3})\b", section) or [None, ""])[1],
            "days_times": get("MTG_DAYTIME"),
            "room": get("MTG_ROOM"),
            "instructor": get("MTG_INSTR"),
            "dates": get("MTG_TOPIC") or get("MTG_DATES"),
            "status": (img.get("alt") or img.get("title") or "") if img else _cell(status_el),
        })
    return rows


DAY = {"Mo": 0, "Tu": 1, "We": 2, "Th": 3, "Fr": 4, "Sa": 5, "Su": 6}
TIME_RE = re.compile(r"((?:Mo|Tu|We|Th|Fr|Sa|Su)+)\s+(\d{1,2}:\d{2}\s*[AP]?M?)\s*-\s*(\d{1,2}:\d{2}\s*[AP]?M?)", re.I)


def _minutes(t: str) -> int:
    m = re.match(r"(\d{1,2}):(\d{2})\s*([AP]M)?", t.strip(), re.I)
    hh, mm, ap = int(m.group(1)), int(m.group(2)), (m.group(3) or "").upper()
    if ap == "PM" and hh != 12:
        hh += 12
    if ap == "AM" and hh == 12:
        hh = 0
    return hh * 60 + mm


def meetings(days_times: str) -> list[dict]:
    """'MoWe 10:30AM - 11:50AM' -> [{day: 0, start: 630, end: 710}, {day: 2, ...}] (minutes from midnight)."""
    out = []
    for m in TIME_RE.finditer(days_times or ""):
        start, end = _minutes(m.group(2)), _minutes(m.group(3))
        for d in re.findall(r"Mo|Tu|We|Th|Fr|Sa|Su", m.group(1)):
            out.append({"day": DAY[d], "start": start, "end": end})
    return out


def parse_term(term_dir: Path) -> dict:
    """All result pages of one term -> {code: {title, sections: [...]}}."""
    courses: dict[str, dict] = {}
    seen = set()
    for f in sorted(term_dir.glob("*.html")):
        for r in parse_results(f.read_text(encoding="utf-8")):
            key = (r["code"], r["class_nbr"], r["section"])
            if not r["code"] or key in seen:
                continue
            seen.add(key)
            c = courses.setdefault(r["code"], {"title": r.get("title", ""), "sections": []})
            c["sections"].append({k: r[k] for k in ("class_nbr", "section", "component", "days_times", "room",
                                                     "instructor", "dates", "status")} | {"meetings": meetings(r["days_times"])})
    return courses


def parse_all(classes_dir: Path = CLASSES_DIR, out_dir: Path | None = None) -> dict:
    from cuhksz_courses.sis_reqs import latest_dir

    out_dir = out_dir or latest_dir(ROOT)
    terms = {}
    for term_dir in sorted(p for p in classes_dir.iterdir() if p.is_dir() and not p.name.startswith("_")):
        meta_file = term_dir / "term.json"
        meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else {"label": term_dir.name}
        terms[term_dir.name] = {**meta, "courses": parse_term(term_dir)}
    out = out_dir / "classes.json"
    out.write_text(json.dumps({"parsed_at": datetime.now().isoformat(timespec="seconds"), "terms": terms},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    return {"out": str(out), "terms": {k: {"label": v.get("label"), "courses": len(v["courses"]),
                                           "sections": sum(len(c["sections"]) for c in v["courses"].values())}
                                       for k, v in terms.items()}}


# ---------------------------------------------------------------- browser helpers


def search_frame(page, timeout: float = 20):
    """The frame holding Class Search (the form or its results)."""
    deadline = time.time() + timeout
    while True:
        fallback = None
        for fr in page.frames:
            try:
                if not fr.locator('input[name="ICStateNum"]').count():
                    continue
                html = fr.content()
                if page_kind(html) in ("form", "results"):
                    return fr
                if "CLASS_SRCH" in html or "SSR_CLSRCH" in html:  # e.g. the ">50 classes, continue?" page
                    fallback = fr
            except Exception:
                pass
        if fallback is not None:
            return fallback
        if time.time() > deadline:
            raise PSMessage("Class Search frame not found")
        time.sleep(0.3)


def _state(fr) -> str:
    try:
        return fr.locator('input[name="ICStateNum"]').first.get_attribute("value", timeout=2000) or ""
    except Exception:
        return ""


def _message(fr) -> str:
    """PeopleSoft message text on the page (modal alert or inline), dismissed if it has an OK button."""
    for sel in ("#alertmsg", "[id^='DERIVED_CLSSRCH_ERROR_TEXT']", "[id^='DERIVED_SSE_DSP_SSR_MSG_TEXT']", ".PSERRORTEXT"):
        try:
            box = fr.locator(sel)
            if box.count() and box.first.is_visible():
                text = _clean(box.first.inner_text())
                if sel == "#alertmsg":
                    for ok in ('[id="#ICOK"]', "input[value='OK']"):
                        if fr.locator(ok).count():
                            fr.locator(ok).first.click(timeout=3000)
                            break
                if text:
                    return text
        except Exception:
            continue
    return ""


def act(page, action: str, until, timeout: float = 60, delay: float = 0.4) -> str:
    fr = search_frame(page)
    before = _state(fr)
    try:
        fr.evaluate("a => submitAction_win0(document.win0, a)", action)
    except Exception:
        pass
    return wait_change(page, before, until, timeout, delay)


def wait_change(page, before: str, until, timeout: float = 60, delay: float = 0.4) -> str:
    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(0.3)
        try:
            fr = search_frame(page, 5)
        except PSMessage:
            continue
        try:
            if fr.locator("#WAIT_win0").first.is_visible():
                continue
        except Exception:
            pass
        if _state(fr) == before:
            continue
        html = fr.content()
        if until(html):
            time.sleep(delay)
            return html
    raise PSMessage("timeout waiting for SIS")


def set_select(page, prefix: str, value: str) -> str:
    """Pick an option; PeopleSoft may refresh the page on change, so wait if the state number moves."""
    fr = search_frame(page)
    before = _state(fr)
    fr.locator(f"select[id^='{prefix}']").first.select_option(value)
    time.sleep(0.6)
    fr = search_frame(page)
    if _state(fr) != before:
        return wait_change(page, before, lambda h: page_kind(h) == "form", timeout=30)
    return fr.content()


def set_checkbox(page, prefix: str, checked: bool) -> None:
    fr = search_frame(page)
    box = fr.locator(f"input[type=checkbox][id^='{prefix}']")
    if box.count() and box.first.is_checked() != checked:
        box.first.click()
        time.sleep(0.6)


def set_text(page, prefix: str, text: str) -> None:
    fr = search_frame(page)
    box = fr.locator(f"input[type=text][id^='{prefix}'], input:not([type])[id^='{prefix}']")
    if box.count():
        box.first.fill(text)


def open_search(page) -> str:
    for url in SEARCH_URLS:
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60_000)
            fr = search_frame(page, 25)
            html = fr.content()
            if page_kind(html) == "results":
                html = act(page, MODIFY, lambda h: page_kind(h) == "form")
            if page_kind(html) == "form":
                return html
        except Exception:
            continue
    raise PSMessage("Class Search did not open by URL")


# ---------------------------------------------------------------- record (manual)


def record(out: Path = RECORD_DIR) -> int:
    from playwright.sync_api import sync_playwright

    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        ctx = launch(p, profile=PROFILE_DIR)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            try:
                page.goto(LOGIN_URL, wait_until="domcontentloaded", timeout=60_000)
            except Exception:
                pass
            print("\n1. Log in to SIS in the browser window.")
            print("2. Open Class Search (the menu path you normally use).")
            print("3. Pick next term, ONE subject (e.g. AIE), untick 'open classes only', press Search.")
            print("4. Open one class's details, go back, then press 'Modify Search'.")
            print("Every page state is saved. Press Enter here when you are done.\n")
            stop = threading.Event()
            threading.Thread(target=lambda: (input(), stop.set()), daemon=True).start()
            seen: dict[str, str] = {}
            n = 0
            while not stop.is_set():
                for i, fr in enumerate(list(page.frames)):
                    try:
                        if not fr.locator('input[name="ICStateNum"]').count():
                            continue
                        key = f"{fr.url.split('?')[0]}|{_state(fr)}"
                        if seen.get(f"f{i}") == key:
                            continue
                        html = fr.content()
                        seen[f"f{i}"] = key
                        n += 1
                        name = f"{n:03d}-{page_kind(html)}-{safe(fr.url.split('/c/')[-1].split('?')[0])[:60]}.html"
                        (out / name).write_text(redact(html), encoding="utf-8")
                        (out / "index.jsonl").open("a", encoding="utf-8").write(
                            json.dumps({"n": n, "file": name, "url": fr.url.split("?")[0], "state": _state(fr),
                                        "kind": page_kind(html), "at": datetime.now().isoformat(timespec="seconds")}) + "\n")
                        print(f"  saved {name}")
                    except Exception:
                        continue
                page.wait_for_timeout(700)
            print(f"\n{n} page states saved in {out}")
            return 0
        finally:
            try:
                ctx.close()
            except Exception:
                pass


# ---------------------------------------------------------------- crawl (automatic)


class ClassCrawler:
    def __init__(self, page, out: Path = CLASSES_DIR, log=print, subject_mode: str = "select"):
        self.page, self.out, self.log, self.subject_mode = page, out, log, subject_mode

    def _done(self, term_dir: Path) -> set[str]:
        f = term_dir / "index.jsonl"
        if not f.exists():
            return set()
        return {json.loads(l)["key"] for l in f.read_text(encoding="utf-8").splitlines() if l.strip()
                and json.loads(l).get("status") in ("ok", "empty")}

    def _note(self, term_dir: Path, rec: dict) -> None:
        rec["at"] = datetime.now().isoformat(timespec="seconds")
        with (term_dir / "index.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def search_once(self, term_dir: Path, key: str, subject: str, career: str | None, nbr_prefix: str = "") -> str:
        """Run one search from the form; save the results page. Returns 'ok' | 'empty' | 'too_many'."""
        if career is not None:
            set_select(self.page, P_CAREER, career)
        if self.subject_mode == "text":
            set_text(self.page, P_SUBJECT, subject)
        else:
            set_select(self.page, P_SUBJECT, subject)
        set_checkbox(self.page, P_OPEN, False)
        set_text(self.page, P_NBR, nbr_prefix)
        if nbr_prefix:
            ops = form_options(search_frame(self.page).content(), P_NBR_OP)
            begins = next((o["value"] for o in ops if re.search(r"begin|start", o["label"], re.I)), None)
            if begins:
                set_select(self.page, P_NBR_OP, begins)
        fr = search_frame(self.page)
        before = _state(fr)
        fr.evaluate("a => submitAction_win0(document.win0, a)", SEARCH)
        deadline = time.time() + 90
        while time.time() < deadline:
            time.sleep(0.4)
            try:
                fr = search_frame(self.page, 10)
            except PSMessage:
                continue
            if _state(fr) == before:  # old page still showing (and maybe an old message)
                continue
            try:
                if fr.locator("#WAIT_win0").first.is_visible():
                    continue
            except Exception:
                pass
            html = fr.content()
            if page_kind(html) == "results":
                (term_dir / f"{key}.html").write_text(redact(html), encoding="utf-8")
                act(self.page, MODIFY, lambda h: page_kind(h) == "form")
                return "ok"
            if fr.locator("[id='#ICSave']").count():  # "more than 50 classes, continue?"
                before = _state(fr)
                fr.evaluate("a => submitAction_win0(document.win0, a)", "#ICSave")
                continue
            msg = _message(fr)
            if msg:
                if TOO_MANY.search(msg):
                    return "too_many"
                if NO_RESULTS.search(msg) or (self.subject_mode == "text" and INVALID.search(msg)):
                    return "empty"
                if "not authorized" in msg.lower():
                    raise AuthError(msg)
                if "criteria" in msg.lower():
                    raise PSMessage(f"{msg} (try again with --by-career)")
                raise PSMessage(msg)
        raise PSMessage(f"no results page for {key}")

    def crawl_term(self, term: dict, subjects: list[dict], careers: list[dict | None]) -> dict:
        term_dir = self.out / safe(term["label"])
        term_dir.mkdir(parents=True, exist_ok=True)
        (term_dir / "term.json").write_text(json.dumps(term, ensure_ascii=False), encoding="utf-8")
        done = self._done(term_dir)
        stats = {"ok": 0, "empty": 0, "split": 0, "failed": 0, "skipped": 0}
        for s in subjects:
            for car in careers:
                key = safe(s["value"] + (f"-{car['value']}" if car else ""))
                if key in done:
                    stats["skipped"] += 1
                    continue
                t0 = time.time()
                try:
                    status = self.search_once(term_dir, key, s["value"], car["value"] if car else None)
                    if status == "too_many":  # split by the first digit of the course number
                        stats["split"] += 1
                        for d in "123456789":
                            sub = f"{key}-{d}"
                            if sub in done:
                                continue
                            st = self.search_once(term_dir, sub, s["value"], car["value"] if car else None, d)
                            self._note(term_dir, {"key": sub, "status": st})
                        set_text(self.page, P_NBR, "")
                        status = "ok"
                    self._note(term_dir, {"key": key, "status": status})
                    stats[status] += 1
                    self.log(f"   {key}: {status}  {time.time() - t0:.1f}s")
                except AuthError:
                    raise
                except PSMessage as e:
                    stats["failed"] += 1
                    self._note(term_dir, {"key": key, "status": "failed", "error": str(e)})
                    self.log(f"   ! {key}: {e}")
                    self._debug(term_dir, key)
                    open_search(self.page)
                    set_select(self.page, P_TERM, term["value"])
        return stats

    def _debug(self, term_dir: Path, key: str) -> None:
        d = term_dir / "_debug"
        d.mkdir(exist_ok=True)
        try:
            self.page.screenshot(path=str(d / f"{key}.png"))
            (d / f"{key}.html").write_text(redact(search_frame(self.page, 5).content()), encoding="utf-8")
        except Exception:
            pass


def keep_form(html: str, name: str, out: Path = RECORD_DIR) -> Path:
    """Save the Class Search form as SIS showed it (redacted), so a failed run still shows the real page."""
    out.mkdir(parents=True, exist_ok=True)
    f = out / f"{datetime.now():%Y%m%d-%H%M%S}-{safe(name)}.html"
    f.write_text(redact(html), encoding="utf-8")
    return f


def run_crawl(page, html: str, terms: list[str] | None, subjects: set[str] | None = None, by_career: bool = False,
              list_only: bool = False, limit: int | None = None, out: Path = CLASSES_DIR, log=print,
              fallback_subjects: list[str] | None = None) -> int:
    """Everything after login, starting on the Class Search form ``html``."""
    kept = keep_form(html, "form", out / "_record")
    term_opts = form_options(html, P_TERM)
    log("Terms SIS offers: " + "; ".join(f"{o['label']} [{o['value']}]" for o in term_opts))
    if not term_opts:
        log(f"No term list on the Class Search page. The page is saved in {kept}")
        return 1
    if list_only:
        return 0
    chosen, problem = pick_terms(term_opts, terms)
    if problem:
        log(f"Which term? {problem}.")
        return 1
    fallback = catalog_subjects() if fallback_subjects is None else fallback_subjects
    for term in chosen:
        log(f"\n== {term['label']}")
        html = set_select(page, P_TERM, term["value"])
        kept = keep_form(html, f"form-{term['value']}", out / "_record")
        mode, subs = form_subjects(html, fallback)
        if mode == "none" or not subs:
            log(f"   Could not find the subject field on the form, so nothing was searched. The page is saved in {kept};")
            log("   share it (or run `sis classes record`) so the crawler can be adapted.")
            return 1
        if mode == "text":
            log(f"   The subject field is a text box: typing the {len(subs)} subject codes from the SIS catalogue.")
        if subjects:
            subs = [x for x in subs if x["value"] in subjects]
        if limit:
            subs = subs[:limit]
        careers = form_options(html, P_CAREER) if by_career else [None]
        log(f"   {len(subs)} subjects" + (f" x {len(careers)} careers" if by_career else ""))
        try:
            stats = ClassCrawler(page, out, log, mode).crawl_term(term, subs, careers)
        except AuthError as e:
            log(f"\nSTOP: {e}. Log in again and rerun: it resumes.")
            return 1
        log(f"   done: {stats}")
        if not stats["ok"] and not stats["skipped"]:
            log("   No result page was saved for this term. Screenshots of the failures are in " + str(out / safe(term["label"]) / "_debug"))
            return 1
    log("\nNow disconnect the VPN and run:  uv run cuhksz-courses sis classes parse")
    return 0


def crawl(terms: list[str] | None = None, subjects: set[str] | None = None, by_career: bool = False,
          list_only: bool = False, limit: int | None = None) -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright is missing. Run once (off VPN):  uv sync --extra sis")
        return 2
    with sync_playwright() as p:
        ctx = launch(p, profile=PROFILE_DIR)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            try:
                page.goto(LOGIN_URL, wait_until="domcontentloaded", timeout=60_000)
            except Exception:
                pass
            print("\nLog in to SIS in the browser window (skip if you are already in).")
            input("When you see your SIS home page, press Enter here... ")
            try:
                html = open_search(page)
            except PSMessage:
                print("Could not open Class Search by URL. Open it yourself in the window (normal menu path),")
                input("then press Enter here... ")
                html = search_frame(page, 30).content()
                if page_kind(html) != "form":
                    print("That page does not look like the Class Search form. Run `sis classes record` instead and")
                    print("click through one search by hand, so the page structure can be learned.")
                    return 1
            return run_crawl(page, html, terms, subjects, by_career, list_only, limit)
        finally:
            try:
                ctx.close()
            except Exception:
                pass
