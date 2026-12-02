"""SIS Class Search: which classes run in a term (sections, times, rooms, instructors).

Three commands, all resumable, all keep the raw HTML (parser fixes never need SIS again):

* ``record``  You click through one search by hand; every page state is saved to
              raw/sis/classes/_record/. This shows the real page structure.
* ``crawl``   Automatic: for each term and subject, search with "open classes only"
              off and save the result pages to raw/sis/classes/<term>/.
* ``parse``   Offline: result pages -> data/sis/<snapshot>/classes.json.

How the real CUHK-SZ form behaves (learned from pages saved on 2026-11-29):

* "Select at least 2 search criteria". "Show open classes only" counts as one, so with
  it unticked a subject alone is refused. The crawler adds "course number <= 5" (see
  NBR_VALUE), which matches every undergraduate class; if SIS still refuses, it searches
  career by career.
* Changing the term or the subject posts the form back to SIS (an AJAX round trip).
  Touching the next field before that answer arrives loses the change, so every step
  waits until SIS is idle and the state number has moved.
* Results show at most 3 sections per course ("First 1-3 of 6"); each course's
  "View All Sections" link has to be pressed before the page is saved.
* Messages can come as a browser alert, so the crawler listens for dialogs.

Elements are found by PeopleSoft id *prefix* (the numeric suffixes differ between
installations). Ids used:
    CLASS_SRCH_WRK2_STRM$...              term dropdown
    SSR_CLSRCH_WRK_SUBJECT$...            subject dropdown (a text box on some sites)
    SSR_CLSRCH_WRK_ACAD_CAREER$...        career dropdown
    SSR_CLSRCH_WRK_SSR_OPEN_ONLY$...      "show open classes only" checkbox
    SSR_CLSRCH_WRK_CATALOG_NBR$... / SSR_CLSRCH_WRK_SSR_EXACT_MATCH1$...  course number + operator
    CLASS_SRCH_WRK2_SSR_PB_CLASS_SRCH     Search
    CLASS_SRCH_WRK2_SSR_PB_MODIFY         Modify Search (back to the form)
    DERIVED_CLSRCH_SSS_PAGE_KEYDESCR      "CUHK(SZ) | 2026-27 Term 2" above the results
    DERIVED_CLSRCH_DESCR200$i             course header in the results ("AIE 1001 - ...")
    DERIVED_CLSRCH_SSR_CLASSNAME_LONG$j   section "L01-LEC(4236)" (class number in brackets)
    MTG_DAYTIME$j MTG_ROOM$j MTG_INSTR$j MTG_TOPIC$j  meetings, one line each
    SSR_CLS_DTL_WRK_ENRL_TOT$j SSR_CLS_DTL_WRK_ENRL_CAP$j  enrolled / capacity
    $ICFieldN$hviewall$i                  "View All Sections" of course i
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
P_SUBJECT = "SSR_CLSRCH_WRK_SUBJECT"  # a dropdown on CUHK-SZ, a text box with a lookup on some other sites
P_CAREER = "SSR_CLSRCH_WRK_ACAD_CAREER"
P_OPEN = "SSR_CLSRCH_WRK_SSR_OPEN_ONLY"
P_NBR = "SSR_CLSRCH_WRK_CATALOG_NBR"
P_NBR_OP = "SSR_CLSRCH_WRK_SSR_EXACT_MATCH1"
SEARCH = "CLASS_SRCH_WRK2_SSR_PB_CLASS_SRCH"
MODIFY = "CLASS_SRCH_WRK2_SSR_PB_MODIFY"
TOO_MANY = re.compile(r"exceed(s)? the maximum|maximum limit|too many", re.I)
NO_RESULTS = re.compile(r"no results|returns no|no classes found|no class sections", re.I)
INVALID = re.compile(r"invalid value|not valid|does not exist", re.I)  # a typed subject SIS does not know
CRITERIA = re.compile(r"at least \d+ search criteria|additional (search )?criteria|more criteria", re.I)
# The second search criterion. SIS compares course numbers as text: ">= 0" (2026-12-02 run) returned
# only postgraduate courses (5000+), no 1000-4000 ones. "<= 5" takes every number from 1000 to 4999
# ("5001" > "5" as text). The postgraduate pages of the ">= 0" run are kept as ge0-*.html.
NBR_OP_LABEL = r"less than or equal|at most|<="
NBR_VALUE = "5000"
MAX_EXPAND = 400  # "View All Sections" clicks per results page, a guard against a link that never goes away


def safe(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", text).strip("_")


# ---------------------------------------------------------------- parsing (pure)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("\xa0", " ")).strip()


def _cell(el) -> str:
    return _clean(el.get_text(" ")) if el is not None else ""


def _lines(el) -> list[str]:
    """A cell's lines (PeopleSoft puts one meeting per <br>)."""
    if el is None:
        return []
    for br in el.find_all("br"):
        br.replace_with("\n")
    return [x for x in (_clean(t) for t in el.get_text("").split("\n")) if x]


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


def _catalog(root: Path = ROOT) -> list[str]:
    snaps = sorted((root / "data" / "sis").glob("*/catalog.json"))
    if not snaps:
        return []
    courses = json.loads(snaps[-1].read_text(encoding="utf-8")).get("courses", {})
    return list(courses.keys() if isinstance(courses, dict) else [c.get("code", "") for c in courses])


def catalog_subjects(root: Path = ROOT) -> list[str]:
    """Subject codes from the newest SIS catalogue snapshot (for a form whose subject field is a text box)."""
    return sorted({m.group(0) for c in _catalog(root) if (m := re.match(r"[A-Z]{2,8}", c))})


def catalog_numbers(subject: str, codes: list[str] | None = None) -> list[str]:
    """Course numbers the catalogue knows for one subject ("AIE" -> ["1001", "1101", ...])."""
    codes = _catalog() if codes is None else codes
    return sorted({m.group(1) for c in codes if (m := re.fullmatch(re.escape(subject) + r"(\d{4}[A-Z]{0,2})", c))})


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


HEADER_RE = re.compile(r"^\s*([A-Z]{2,8})\s+(\d{4}[A-Z]{0,2})\s*-\s*(.*)$")
SECTION_RE = re.compile(r"^(.*?)\s*\((\d+)\)\s*$")  # "L01-LEC(4236)" -> "L01-LEC", "4236"


def results_term(html: str) -> str:
    """The term the results are for: "CUHK(SZ) | 2026-27 Term 1" -> "2026-27 Term 1" ("" if not shown)."""
    el = BeautifulSoup(html, "html.parser").find(id="DERIVED_CLSRCH_SSS_PAGE_KEYDESCR")
    return _cell(el).split("|")[-1].strip() if el else ""


def results_subjects(html: str) -> set[str]:
    soup = BeautifulSoup(html, "html.parser")
    return {m.group(1) for el in soup.find_all(id=re.compile(r"^DERIVED_CLSRCH_DESCR200\$\d+$"))
            if (m := HEADER_RE.match(_cell(el)))}


def collapsed_groups(html: str) -> list[str]:
    """Ids of the "View All Sections" links still on the page (courses showing only some sections).
    Once pressed, SIS keeps the link under the same id but renames it "View 3": that one is done."""
    soup = BeautifulSoup(html, "html.parser")
    return [a["id"] for a in soup.find_all("a", id=re.compile(r"^\$ICField\d+\$hviewall\$\d+$"))
            if re.match(r"view all", _cell(a), re.I)]


def check_results(html: str, term_label: str, subject: str) -> str:
    """Why this results page is not the search we asked for ("" when it is)."""
    shown = results_term(html)
    if shown and shown.lower() != term_label.lower():
        return f"SIS showed results for {shown}, not {term_label}"
    subs = results_subjects(html)
    if subs and subs != {subject}:
        return f"SIS showed subject(s) {', '.join(sorted(subs))}, not {subject}"
    return ""


def parse_results(html: str) -> list[dict]:
    """One row per class section, each tagged with the course header above it.

    Two layouts: CUHK-SZ's (section and class number together in
    DERIVED_CLSRCH_SSR_CLASSNAME_LONG) and stock Campus Solutions (MTG_CLASS_NBR + MTG_CLASSNAME)."""
    soup = BeautifulSoup(html, "html.parser")
    rows, course, used = [], {}, set()
    pat = re.compile(r"^(DERIVED_CLSRCH_DESCR200|MTG_CLASS_NBR|DERIVED_CLSRCH_SSR_CLASSNAME_LONG)\$(\d+)$")
    for el in soup.find_all(id=pat):
        kind, n = pat.match(el["id"]).groups()
        if kind == "DERIVED_CLSRCH_DESCR200":
            m = HEADER_RE.match(_cell(el))
            course = {"subject": m.group(1), "nbr": m.group(2), "title": m.group(3).strip()} if m else {"raw_header": _cell(el)}
            continue
        if n in used:  # both layouts' ids on one row
            continue
        used.add(n)
        get = lambda name: soup.find(id=f"{name}${n}")  # noqa: E731
        if kind == "MTG_CLASS_NBR":
            class_nbr, section = _cell(el), (_lines(get("MTG_CLASSNAME")) or [""])[0]
        else:
            long = _cell(el)
            m = SECTION_RE.match(long)
            section, class_nbr = (m.group(1), m.group(2)) if m else (long, "")
        status_el = soup.find(id=f"win0divDERIVED_CLSRCH_SSR_STATUS_LONG${n}")
        img = status_el.find("img") if status_el else None
        # On CUHK-SZ the meeting cells have their own running number (MTG_DAYTIME$m), not the section's;
        # they sit in the section's meeting rows trSSR_CLSRCH_MTG1$<n>_row<k>, one row per meeting.
        mtg_rows = soup.find_all(id=re.compile(rf"^trSSR_CLSRCH_MTG\d*\${n}_row\d+$"))
        if mtg_rows:
            cells = lambda name: [x for r in mtg_rows for x in _lines(r.find(id=re.compile(rf"^{name}\$\d+$")))]  # noqa: E731
        else:  # stock layout and old mock pages: one set of cells per section, same number
            cells = lambda name: _lines(get(name))  # noqa: E731
        times, rooms, instr, dates = (cells(x) for x in ("MTG_DAYTIME", "MTG_ROOM", "MTG_INSTR", "MTG_TOPIC"))
        slots = [{"days_times": t,
                  "room": rooms[i] if i < len(rooms) else (rooms[-1] if rooms else ""),
                  "instructor": instr[i] if i < len(instr) else (instr[-1] if instr else ""),
                  "dates": dates[i] if i < len(dates) else (dates[-1] if dates else "")} for i, t in enumerate(times)]
        num = lambda name: (int(x) if (x := _cell(get(name))).isdigit() else None)  # noqa: E731
        rows.append({
            **course,
            "code": f"{course.get('subject', '')}{course.get('nbr', '')}",
            "class_nbr": class_nbr,
            "section": section,
            "component": (re.search(r"-([A-Z]{3})\b", section) or [None, ""])[1],
            "days_times": " / ".join(times),
            "room": " / ".join(dict.fromkeys(rooms)),
            "instructor": ", ".join(dict.fromkeys(instr)),
            "dates": " / ".join(dict.fromkeys(dates)),
            "slots": slots,
            "status": (img.get("alt") or img.get("title") or "") if img else _cell(status_el),
            "enrolled": num("SSR_CLS_DTL_WRK_ENRL_TOT"),
            "capacity": num("SSR_CLS_DTL_WRK_ENRL_CAP"),
            "session": _cell(get("PSXLATITEM_XLATSHORTNAME")),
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


def _slot_meetings(slots: list[dict]) -> list[dict]:
    """Meetings of all a section's lines, each carrying its own room."""
    return [{**m, "room": s["room"]} for s in slots for m in meetings(s["days_times"])]


SECTION_KEYS = ("class_nbr", "section", "component", "days_times", "room", "instructor", "dates", "status",
                "enrolled", "capacity", "session")


def parse_term(term_dir: Path) -> dict:
    """All result pages of one term -> {code: {title, sections: [...]}}. A page whose results are for
    another term (checked against term.json) is skipped."""
    meta_file = term_dir / "term.json"
    label = json.loads(meta_file.read_text(encoding="utf-8")).get("label", "") if meta_file.exists() else ""
    courses: dict[str, dict] = {}
    seen = set()
    for f in sorted(term_dir.glob("*.html")):
        html = f.read_text(encoding="utf-8")
        shown = results_term(html)
        if label and shown and shown.lower() != label.lower():
            continue
        for r in parse_results(html):
            key = (r["code"], r["class_nbr"], r["section"])
            if not r["code"] or key in seen:
                continue
            seen.add(key)
            c = courses.setdefault(r["code"], {"title": r.get("title", ""), "sections": []})
            c["sections"].append({k: r.get(k) for k in SECTION_KEYS}
                                 | {"meetings": _slot_meetings(r["slots"]) or meetings(r["days_times"])})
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


def redact_classes(html: str) -> str:
    """redact() plus the student's name in the page banner."""
    html = redact(html)
    return re.sub(r'(<span[^>]*id="DERIVED_SSTSNAV_PERSON_NAME"[^>]*>)[^<]*', r"\1", html)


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


BUSY_JS = """() => {
  try { if (typeof isLoaderInProcess === 'function' && isLoaderInProcess()) return true; } catch (e) {}
  const w = document.getElementById('WAIT_win0');
  if (!w) return false;
  const s = getComputedStyle(w);
  return s.display !== 'none' && s.visibility !== 'hidden';
}"""


def _busy(fr) -> bool:
    try:
        return bool(fr.evaluate(BUSY_JS))
    except Exception:
        return True  # the frame is being replaced


class Dialogs:
    """Browser alerts/confirms (PeopleSoft may show its messages this way): remembered, then accepted."""

    def __init__(self, page):
        self.messages: list[str] = []
        page.on("dialog", self._on)

    def _on(self, dialog) -> None:
        self.messages.append(_clean(dialog.message))
        try:
            dialog.accept()
        except Exception:
            pass

    def pop(self) -> str:
        return self.messages.pop() if self.messages else ""


def _message(page, fr) -> str:
    """PeopleSoft message text on the page (modal or inline), dismissed if it has an OK button."""
    sels = ("#alertmsg", "#pt_modals .PSMODALCONTENT", "[id^='DERIVED_CLSMSG_ERROR_TEXT']",  # CUHK-SZ's yellow box
            "[id^='DERIVED_CLSSRCH_ERROR_TEXT']",
            "[id^='DERIVED_SSE_DSP_SSR_MSG_TEXT']", ".PSERRORTEXT", ".PSMSGTEXT")
    for f in [fr, *[x for x in page.frames if x != fr]]:
        for sel in sels:
            try:
                box = f.locator(sel)
                if not (box.count() and box.first.is_visible()):
                    continue
                text = _clean(box.first.inner_text())
                if sel in ("#alertmsg", "#pt_modals .PSMODALCONTENT"):
                    for ok in ('[id="#ICOK"]', "input[value='OK']", "#ptModOK_0"):
                        if f.locator(ok).count():
                            f.locator(ok).first.click(timeout=3000)
                            break
                if text:
                    return text
            except Exception:
                continue
    return ""


def wait_idle(page, before: str | None = None, timeout: float = 60, until=None, dialogs: Dialogs | None = None) -> str:
    """Wait until SIS has answered: not processing, and (if ``before`` is given) a new state number.
    Returns the frame's HTML. A browser dialog that appears meanwhile is raised as PSMessage."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(0.3)
        if dialogs and dialogs.messages:
            raise PSMessage(dialogs.pop())
        try:
            fr = search_frame(page, 5)
        except PSMessage:
            continue
        if _busy(fr):
            continue
        if before is not None and _state(fr) == before:
            continue
        html = fr.content()
        if until is None or until(html):
            time.sleep(0.3)
            return search_frame(page, 5).content()
    raise PSMessage("timeout waiting for SIS")


def submit(page, action: str, until=None, timeout: float = 90, dialogs: Dialogs | None = None) -> str:
    """Press a PeopleSoft button/link by its id and wait for the answer."""
    wait_idle(page, timeout=30, dialogs=dialogs)
    fr = search_frame(page)
    before = _state(fr)
    fr.evaluate("a => submitAction_win0(document.win0, a)", action)
    return wait_idle(page, before, timeout, until, dialogs)


def set_select(page, prefix: str, value: str, dialogs: Dialogs | None = None) -> str:
    """Pick an option. If the dropdown posts back to SIS on change (term, subject), wait for that
    answer before anything else touches the form."""
    wait_idle(page, timeout=30, dialogs=dialogs)
    fr = search_frame(page)
    sel = fr.locator(f"select[id^='{prefix}']").first
    if (sel.input_value() or "") == value:
        return fr.content()
    posts = "submitAction" in (sel.get_attribute("onchange") or "")
    before = _state(fr)
    sel.select_option(value)
    if posts:
        return wait_idle(page, before, 45, dialogs=dialogs)
    time.sleep(0.3)
    return wait_idle(page, timeout=30, dialogs=dialogs)


def set_checkbox(page, prefix: str, checked: bool) -> None:
    fr = search_frame(page)
    box = fr.locator(f"input[type=checkbox][id^='{prefix}']")
    if box.count() and box.first.is_checked() != checked:
        box.first.click()
        time.sleep(0.3)


def set_text(page, prefix: str, text: str) -> None:
    fr = search_frame(page)
    box = fr.locator(f"input[type=text][id^='{prefix}'], input:not([type])[id^='{prefix}']")
    if box.count() and box.first.input_value() != text:
        box.first.fill(text)


def open_search(page) -> str:
    for url in SEARCH_URLS:
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60_000)
            fr = search_frame(page, 25)
            html = fr.content()
            if page_kind(html) == "results":
                html = submit(page, MODIFY, lambda h: page_kind(h) == "form")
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
                        (out / name).write_text(redact_classes(html), encoding="utf-8")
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
    def __init__(self, page, out: Path = CLASSES_DIR, log=print, subject_mode: str = "select",
                 careers: list[dict] | None = None, catalog: list[str] | None = None):
        self.page, self.out, self.log, self.subject_mode = page, out, log, subject_mode
        self.careers = careers or []
        self.catalog = catalog
        self.dialogs = Dialogs(page)
        self.term: dict = {}
        self.career_first = False  # set once SIS refuses "subject + course number <= 5" as 2 criteria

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

    def _back_to_form(self) -> None:
        html = search_frame(self.page).content()
        if page_kind(html) != "form":
            submit(self.page, MODIFY, lambda h: page_kind(h) == "form", dialogs=self.dialogs)
        if self.term:
            set_select(self.page, P_TERM, self.term["value"], self.dialogs)

    def _fill(self, subject: str, career: str, nbr: str, exact: bool) -> None:
        """Fill the form for one search. Course number "<= 5" is the second criterion (NBR_OP_LABEL)."""
        set_select(self.page, P_TERM, self.term["value"], self.dialogs)
        if self.subject_mode == "text":
            set_text(self.page, P_SUBJECT, subject)
        else:
            set_select(self.page, P_SUBJECT, subject, self.dialogs)
        if form_options(search_frame(self.page).content(), P_CAREER):
            set_select(self.page, P_CAREER, career, self.dialogs)
        ops = form_options(search_frame(self.page).content(), P_NBR_OP)
        want = r"exactly" if exact else NBR_OP_LABEL
        op = next((o["value"] for o in ops if re.search(want, o["label"], re.I)), None)
        if op:
            set_select(self.page, P_NBR_OP, op, self.dialogs)
            set_text(self.page, P_NBR, nbr if exact else NBR_VALUE)
        else:
            set_text(self.page, P_NBR, nbr if exact else "")
        set_checkbox(self.page, P_OPEN, False)
        wait_idle(self.page, timeout=30, dialogs=self.dialogs)

    def _expand_all(self, html: str) -> str:
        """Press every course's "View All Sections" so the page lists all sections."""
        tried: set[str] = set()
        for _ in range(MAX_EXPAND):
            links = [x for x in collapsed_groups(html) if x not in tried]
            if not links:
                return html
            tried.add(links[0])
            html = submit(self.page, links[0], lambda h: page_kind(h) == "results", dialogs=self.dialogs)
        return html

    def search_once(self, term_dir: Path, key: str, subject: str, career: str = "", nbr: str = "",
                    exact: bool = False) -> str:
        """One search from the form; saves the expanded results page as <key>.html.
        Returns 'ok' | 'empty' | 'too_many' | 'criteria'."""
        self._fill(subject, career, nbr, exact)
        fr = search_frame(self.page)
        before = _state(fr)
        self.dialogs.messages.clear()
        fr.evaluate("a => submitAction_win0(document.win0, a)", SEARCH)
        deadline = time.time() + 120
        while time.time() < deadline:
            time.sleep(0.4)
            msg = self.dialogs.pop()
            if not msg:
                try:
                    fr = search_frame(self.page, 10)
                except PSMessage:
                    continue
                if _busy(fr) or _state(fr) == before:  # old page still showing (and maybe an old message)
                    continue
                html = fr.content()
                if page_kind(html) == "results":
                    problem = check_results(html, self.term["label"], subject)
                    if problem:
                        raise PSMessage(problem + " (was the browser window used during the crawl?)")
                    html = self._expand_all(html)
                    (term_dir / f"{key}.html").write_text(redact_classes(html), encoding="utf-8")
                    left = collapsed_groups(html)
                    if left:
                        self.log(f"   ! {key}: {len(left)} course(s) still show only some sections")
                    submit(self.page, MODIFY, lambda h: page_kind(h) == "form", dialogs=self.dialogs)
                    return "ok"
                if fr.locator("[id='#ICSave']").count():  # "more than 50 classes, continue?"
                    before = _state(fr)
                    fr.evaluate("a => submitAction_win0(document.win0, a)", "#ICSave")
                    continue
                msg = _message(self.page, fr)
                if not msg:
                    if page_kind(html) == "form":
                        before = _state(fr)  # the form came back: give a late message a moment, then give up
                        time.sleep(1.5)
                        msg = self.dialogs.pop() or _message(self.page, search_frame(self.page))
                        if not msg:
                            raise PSMessage("SIS returned the search form without results or a message")
                    else:
                        continue
            if TOO_MANY.search(msg):
                return "too_many"
            if NO_RESULTS.search(msg) or (self.subject_mode == "text" and INVALID.search(msg)):
                return "empty"
            if CRITERIA.search(msg):
                return "criteria"
            if "not authorized" in msg.lower():
                raise AuthError(msg)
            raise PSMessage(msg)
        raise PSMessage(f"no results page for {key}")

    def search_tree(self, term_dir: Path, done: set[str], key: str, subject: str, career: str = "") -> str:
        """Search a subject; if SIS says too many results (or wants more criteria), split it by career,
        then by single course number from the catalogue. Every saved page is noted in index.jsonl."""
        if key in done:
            return "skipped"
        if not career and self.careers and self.career_first:
            status = "criteria"
        else:
            status = self.search_once(term_dir, key, subject, career)
            if status in ("ok", "empty"):
                self._note(term_dir, {"key": key, "status": status})
                return status
            self._back_to_form()
            if status == "criteria" and not career:
                self.career_first = True
        if not career and self.careers:
            self.log(f"   {key}: {'searching career by career' if status == 'criteria' else 'too many, splitting by career'}")
            for car in self.careers:
                self.search_tree(term_dir, done, f"{key}-{safe(car['value'])}", subject, car["value"])
        else:
            nbrs = catalog_numbers(subject, self.catalog)
            if not nbrs:
                raise PSMessage(f"{status} and no course numbers to split {subject} by")
            self.log(f"   {key}: {status}, searching {len(nbrs)} course numbers one by one")
            for nbr in nbrs:
                sub = f"{key}-{nbr}"
                if sub in done:
                    continue
                st = self.search_once(term_dir, sub, subject, career, nbr, exact=True)
                if st not in ("ok", "empty"):
                    self._back_to_form()
                    st = "failed"
                self._note(term_dir, {"key": sub, "status": st})
        self._note(term_dir, {"key": key, "status": "ok", "split": True})
        return "ok"

    def crawl_term(self, term: dict, subjects: list[dict]) -> dict:
        self.term = term
        term_dir = self.out / safe(term["label"])
        term_dir.mkdir(parents=True, exist_ok=True)
        (term_dir / "term.json").write_text(json.dumps(term, ensure_ascii=False), encoding="utf-8")
        done = self._done(term_dir)
        stats = {"ok": 0, "empty": 0, "failed": 0, "skipped": 0}
        for s in subjects:
            key = safe(s["value"])
            t0 = time.time()
            try:
                status = self.search_tree(term_dir, done, key, s["value"])
                stats[status] += 1
                if status != "skipped":
                    self.log(f"   {key}: {status}  {time.time() - t0:.1f}s")
            except AuthError:
                raise
            except PSMessage as e:
                stats["failed"] += 1
                self._note(term_dir, {"key": key, "status": "failed", "error": str(e)})
                self.log(f"   ! {key}: {e}")
                self._debug(term_dir, key)
                try:
                    self._back_to_form()
                except PSMessage:
                    open_search(self.page)
                    set_select(self.page, P_TERM, term["value"], self.dialogs)
        return stats

    def _debug(self, term_dir: Path, key: str) -> None:
        d = term_dir / "_debug"
        d.mkdir(exist_ok=True)
        try:
            self.page.screenshot(path=str(d / f"{key}.png"))
            (d / f"{key}.html").write_text(redact_classes(search_frame(self.page, 5).content()), encoding="utf-8")
        except Exception:
            pass


def keep_form(html: str, name: str, out: Path = RECORD_DIR) -> Path:
    """Save the Class Search form as SIS showed it (redacted), so a failed run still shows the real page."""
    out.mkdir(parents=True, exist_ok=True)
    f = out / f"{datetime.now():%Y%m%d-%H%M%S}-{safe(name)}.html"
    f.write_text(redact_classes(html), encoding="utf-8")
    return f


def run_crawl(page, html: str, terms: list[str] | None, subjects: set[str] | None = None, by_career: bool = False,
              list_only: bool = False, limit: int | None = None, out: Path = CLASSES_DIR, log=print,
              fallback_subjects: list[str] | None = None, catalog: list[str] | None = None) -> int:
    """Everything after login, starting on the Class Search form ``html``.
    ``by_career`` is kept for the CLI; careers are now used automatically when a subject needs splitting."""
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
    crawler = None
    for term in chosen:
        log(f"\n== {term['label']}")
        crawler = crawler or ClassCrawler(page, out, log, catalog=catalog)
        html = set_select(page, P_TERM, term["value"], crawler.dialogs)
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
        crawler.subject_mode = mode
        crawler.careers = form_options(html, P_CAREER)
        log(f"   {len(subs)} subjects. Leave the browser window alone until the crawl ends.")
        try:
            stats = crawler.crawl_term(term, subs)
        except AuthError as e:
            log(f"\nSTOP: {e}. Log in again and rerun: it resumes.")
            return 1
        log(f"   done: {stats}")
        if not stats["ok"] and not stats["skipped"] and not stats["empty"]:
            log("   No result page was saved for this term. Screenshots of the failures are in " + str(out / safe(term["label"]) / "_debug"))
            return 1
    log("\nNow run:  uv run cuhksz-courses sis classes parse")
    return 0


def crawl(terms: list[str] | None = None, subjects: set[str] | None = None, by_career: bool = False,
          list_only: bool = False, limit: int | None = None) -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright is missing. Run once:  uv sync --extra sis")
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
