"""SIS (PeopleSoft) course catalogue: crawl every course page, then parse offline.

SIS only works on the campus VPN, and the VPN cuts Claude off, so the work is
split in two:

* ``crawl`` runs unattended in a real browser window while you are on VPN. It
  goes letter -> subject -> course detail -> course outline and saves the raw
  HTML of each page under raw/sis/crawl/. It resumes where it stopped.
* ``parse`` runs offline and turns the saved pages into data/sis/catalog.json.
  A parser bug never needs another VPN session, because the HTML is kept.

PeopleSoft element ids (each id is also the action name sent to the server):
    DERIVED_SSS_BCC_SSR_ALPHANUM_<L>        A-Z / 0-9 bar
    DERIVED_SSS_BCC_SSR_EXPAND_COLLAPS$<s>  expand subject s on the letter page
    CRSE_TITLE$<row>                        open a course (rows numbered across all expanded subjects)
    CUSZ_SAA_DVW_SSR_RSLT_OUTCOME           "View Course Outline" on the detail page
    DERIVED_SAA_CRS_RETURN_PB               "Return" on the detail and outline pages
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
CRAWL_DIR = ROOT / "raw" / "sis" / "crawl"
PROFILE_DIR = ROOT / "raw" / "sis" / ".browser-profile"
CATALOG_JSON = ROOT / "data" / "sis" / "catalog.json"

BASE = "https://sis.cuhk.edu.cn"
LOGIN_URL = f"{BASE}/sso/login_en.html"
CATALOG_URL = (
    f"{BASE}/psp/csprd/EMPLOYEE/HRMS/c/ESTABLISH_COURSES.SSS_BROWSE_CATLG.GBL"
    "?PORTALPARAM_PTCNAV=HC_SSS_BROWSE_CATLG_GBL3&EOPP.SCNode=HRMS&EOPP.SCPortal=EMPLOYEE"
    "&EOPP.SCName=HCSR_CURRICULUM_MANAGEMENT&EOPP.SCLabel=Curriculum%20Management"
    "&EOPP.SCPTfname=HCSR_CURRICULUM_MANAGEMENT"
    "&FolderPath=PORTAL_ROOT_OBJECT.HCSR_CURRICULUM_MANAGEMENT.HCSR_COURSE_CATALOG.HC_SSS_BROWSE_CATLG_GBL3"
    "&IsFolder=false"
)
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
OUTLINE_ACTION = "CUSZ_SAA_DVW_SSR_RSLT_OUTCOME"
RETURN_ACTION = "DERIVED_SAA_CRS_RETURN_PB"

# ---------------------------------------------------------------- parsing (pure)


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ").replace("\t", " ")
    lines = [re.sub(r" {2,}", " ", ln).strip() for ln in text.split("\n")]
    return "\n".join(ln for ln in lines if ln).strip()


def _text(el) -> str:
    if el is None:
        return ""
    if el.name == "textarea":
        return _clean(el.get_text())
    for br in el.find_all("br"):
        br.replace_with("\n")
    return _clean(el.get_text())


def _by_id(soup: BeautifulSoup, id_: str) -> str:
    return _text(soup.find(id=id_))


def _rows(soup: BeautifulSoup, prefix: str) -> dict[int, str]:
    """{n: text} for elements whose id is exactly ``prefix$n``."""
    pat = re.compile("^" + re.escape(prefix) + r"\$(\d+)$")
    out = {}
    for el in soup.find_all(id=pat):
        out[int(pat.match(el["id"]).group(1))] = _text(el)
    return out


HEADING_RE = re.compile(r"^([A-Z]+)\s+(\S+)\s+-\s+(.*)$", re.S)


def parse_heading(soup: BeautifulSoup) -> dict:
    """'MAT 2040 - Linear Algebra' -> subject, nbr, title."""
    h = _by_id(soup, "DERIVED_CRSECAT_DESCR200")
    m = HEADING_RE.match(h)
    if not m:
        return {"subject": "", "nbr": "", "title": h}
    return {"subject": m.group(1), "nbr": m.group(2), "title": m.group(3).strip()}


def page_kind(html: str) -> str:
    """'browse', 'detail', 'outline' or 'other' for a saved catalogue frame."""
    if 'id="CUSZ_OUTLIN_STU_DESCRLONG"' in html:
        return "outline"
    if 'id="SSR_CRSE_OFF_VW_ACAD_CAREER$0"' in html or f'id="{OUTLINE_ACTION}"' in html:
        return "detail"
    if 'id="DERIVED_SSS_BCC_SSR_ALPHANUM_A"' in html:
        return "browse"
    return "other"


SUBJECT_BOX_RE = re.compile(r"^win0divDERIVED_SSS_BCC_GROUP_BOX_1\$(\d+)$")
COURSE_TR_RE = re.compile(r"^trCOURSE_LIST\$(\d+)_row\d+$")
CRSE_NBR_RE = re.compile(r"^CRSE_NBR\$span\$(\d+)$")
CRSE_TITLE_RE = re.compile(r"^CRSE_TITLE\$(\d+)$")


def parse_browse(html: str) -> list[dict]:
    """Subjects on a letter page, with the courses of each expanded subject.

    [{"idx": 2, "code": "AIE", "name": "Artificial Intelligence",
      "courses": [{"row": 103, "nbr": "1001", "title": "Introduction to AI Programming"}, ...]}]
    ``row`` is the CRSE_TITLE$<row> action for that course on this page.
    """
    soup = _soup(html)
    subjects: dict[int, dict] = {}
    for div in soup.find_all("div", id=SUBJECT_BOX_RE):
        idx = int(SUBJECT_BOX_RE.match(div["id"]).group(1))
        label = div.find("td", class_=re.compile("GROUPBOXLABEL"))
        text = _text(label) if label else ""
        code, _, name = text.partition(" - ")
        subjects[idx] = {"idx": idx, "code": code.strip(), "name": name.strip(), "courses": []}
    for tr in soup.find_all("tr", id=COURSE_TR_RE):
        idx = int(COURSE_TR_RE.match(tr["id"]).group(1))
        nbr = tr.find("span", id=CRSE_NBR_RE)
        title = tr.find("a", id=CRSE_TITLE_RE)
        if not (nbr and title) or idx not in subjects:
            continue
        subjects[idx]["courses"].append(
            {"row": int(CRSE_TITLE_RE.match(title["id"]).group(1)), "nbr": _text(nbr), "title": _text(title)}
        )
    return [subjects[i] for i in sorted(subjects)]


def parse_detail(html: str) -> dict:
    soup = _soup(html)
    names, reqs = _rows(soup, "DERIVED_CRSECAT_DESCR"), _rows(soup, "DERIVED_CRSECAT_DESCRSHORT")
    components = [{"name": names[i], "status": reqs.get(i, "")} for i in sorted(names) if names[i]]
    units = _by_id(soup, "DERIVED_CRSECAT_UNITS_RANGE$0")
    try:
        units_num: float | None = float(units)
    except ValueError:
        units_num = None
    return {
        **parse_heading(soup),
        "career": _by_id(soup, "SSR_CRSE_OFF_VW_ACAD_CAREER$0"),
        "units": units_num if units_num is not None else units,
        "grading": _by_id(soup, "SSR_CRSE_OFF_VW_GRADING_BASIS$0"),
        "components": components,
        "campus": _by_id(soup, "CAMPUS_TBL_DESCR$0"),
        "academic_group": _by_id(soup, "ACAD_GROUP_TBL_DESCR$0"),
        "academic_org": _by_id(soup, "ACAD_ORG_TBL_DESCR$0"),
        "enrollment_requirement": _by_id(soup, "DERIVED_CRSECAT_DESCR254A$0"),
        "attributes": _by_id(soup, "DERIVED_CRSECAT_SSR_CRSE_ATTR_LONG$0"),
        "description": _by_id(soup, "SSR_CRSE_OFF_VW_DESCRLONG$0"),
        "has_outline_button": soup.find(id=OUTLINE_ACTION) is not None,
    }


def _hours(text: str) -> float | str:
    try:
        return float(text.replace(",", "."))
    except ValueError:
        return text


def _week(text: str) -> tuple[int, str]:
    m = re.match(r"\d+", text)
    return (int(m.group()) if m else 10**6, text)


READING_RE = re.compile(r"^(CUSZ_READ_TYPE_CUSZ_READING_TYPE|CUSZ_READING_OT_CUSZ_TITLE1)\$(\d+)$")


def parse_outline(html: str) -> dict:
    soup = _soup(html)
    f = lambda name: _by_id(soup, f"CUSZ_OUTLIN_STU_{name}")  # noqa: E731

    kinds, weights = _rows(soup, "CUSZ_ASSESSM_CUSZ_LAM_TYPE_DESC"), _rows(soup, "CUSZ_ASSESSM_LAM_WEIGHT")
    assessment = []
    for i in sorted(kinds):
        w = weights.get(i, "")
        try:
            w = float(w.replace(",", "."))
        except ValueError:
            pass
        assessment.append({"component": kinds[i], "weight": w})

    readings, rtype = [], ""
    chapters = _rows(soup, "CUSZ_READING_OT_CUSZ_CHAPTER_NAME")
    isbns = _rows(soup, "CUSZ_READING_OT_CUSZ_ISBN")
    authors = _rows(soup, "CUSZ_READING_OT_CUSZ_AUTHOR")
    for el in soup.find_all(id=READING_RE):  # document order: a type label precedes its books
        kind, n = READING_RE.match(el["id"]).groups()
        if kind.startswith("CUSZ_READ_TYPE"):
            rtype = _text(el)
            continue
        title = _text(el)
        if title:
            readings.append(
                {"type": rtype, "title": title, "chapter": chapters.get(int(n), ""),
                 "isbn": isbns.get(int(n), ""), "author": authors.get(int(n), "")}
            )

    acts, hours = _rows(soup, "CUSZ_CRSE_COMP_ACTIVITYNAME"), _rows(soup, "CUSZ_CRSE_COMP_CUSZ_HOURS")
    weeks, topics = _rows(soup, "CUSZ_TEACH_PLAN_CUSZ_NUM1"), _rows(soup, "CUSZ_TEACH_PLAN_CUSZ_ACTIVITYNAME")
    plan = sorted(({"week": weeks[i], "topic": topics.get(i, "")} for i in weeks), key=lambda r: _week(r["week"]))

    return {
        **parse_heading(soup),
        "language": f("CUSZ_LANGUAGE_CD"),
        "description_en": f("DESCRLONG"),
        "description_zh": f("CUSZ_CHN_DESCRLONG"),
        "prerequisites": f("CUSZ_PREREQUISITES"),
        "corequisites": f("CUSZ_COREQUISITES"),
        "learning_outcomes": f("CUSZ_CRSE_OUT"),
        "syllabus": f("CUSZ_CRSE_SYLLABUS"),
        "assessment": assessment,
        "feedback": f("CUSZ_CRSE_FEEDBACK"),
        "readings": readings,
        "hours_per_week": [{"activity": acts[i], "hours": _hours(hours.get(i, ""))} for i in sorted(acts)],
        "teaching_plan": plan,
    }


def parse_all(crawl_dir: Path = CRAWL_DIR, out: Path = CATALOG_JSON) -> dict:
    """All saved course pages -> one JSON file. Returns a summary."""
    index = {}
    idx_file = crawl_dir / "index.jsonl"
    if idx_file.exists():
        for line in idx_file.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                index[rec["key"]] = rec
    subjects = {}
    sub_file = crawl_dir / "subjects.json"
    if sub_file.exists():
        subjects = json.loads(sub_file.read_text(encoding="utf-8"))

    courses, problems = {}, []
    for detail_file in sorted(crawl_dir.glob("*/*.detail.html")):
        key = detail_file.name.removesuffix(".detail.html")
        rec = {"key": key, **parse_detail(detail_file.read_text(encoding="utf-8"))}
        rec["code"] = f"{rec['subject']}{rec['nbr']}"
        rec["subject_name"] = subjects.get(rec["subject"], "")
        outline_file = detail_file.with_name(f"{key}.outline.html")
        if outline_file.exists():
            o = parse_outline(outline_file.read_text(encoding="utf-8"))
            if (o["subject"], o["nbr"]) != (rec["subject"], rec["nbr"]):
                problems.append(f"{key}: outline heading is {o['subject']} {o['nbr']}")
            for k in ("subject", "nbr", "title"):
                o.pop(k)
            rec["outline"] = o
        else:
            rec["outline"] = None
            rec["outline_error"] = index.get(key, {}).get("outline_error", "not saved")
        if not rec["subject"]:
            problems.append(f"{key}: no course heading on the detail page")
        courses[key] = rec

    out.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "source": "SIS Browse Course Catalog (sis.cuhk.edu.cn)",
        "parsed_at": datetime.now().isoformat(timespec="seconds"),
        "count": len(courses),
        "courses": courses,
    }
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    with_outline = sum(1 for c in courses.values() if c["outline"])
    return {"courses": len(courses), "with_outline": with_outline,
            "subjects": len({c["subject"] for c in courses.values()}), "problems": problems, "out": str(out)}


# ---------------------------------------------------------------- crawling (needs VPN + Playwright)


class AuthError(RuntimeError):
    """The server refused the outline: the browser is not logged in as you."""


class PSMessage(RuntimeError):
    """PeopleSoft answered an action with a message box."""


def redact(html: str) -> str:
    """Drop the session id before anything is written to disk."""
    html = re.sub(r"""(name=['"]ICSID['"][^>]*?value=['"])[^'"]*""", r"\1REDACTED", html)
    return re.sub(r"""(value=['"])[^'"]*(['"][^>]*?name=['"]ICSID['"])""", r"\1REDACTED\2", html)


def final_no_outline(error: str) -> bool:
    """SIS says this course simply has no outline: asking again will not help."""
    return error == "no outline button" or "No Course Outline" in error


def safe_key(subject: str, nbr: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", f"{subject}{nbr}")


class Crawler:
    def __init__(self, page, out_dir: Path = CRAWL_DIR, delay: float = 0.5, log=print):
        self.page, self.out, self.delay, self.log = page, out_dir, delay, log
        self.out.mkdir(parents=True, exist_ok=True)
        self.index_file = self.out / "index.jsonl"
        self.done = self._load_done()
        self.dialogs: list[str] = []
        page.on("dialog", self._on_dialog)
        self.timings: list[float] = []
        self.auth_streak = 0

    # ----- state

    def _load_done(self) -> set[str]:
        done = set()
        if self.index_file.exists():
            for line in self.index_file.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    if rec.get("status") == "ok" or final_no_outline(rec.get("outline_error", "")):
                        done.add(rec["key"])
        return done

    def _record(self, rec: dict) -> None:
        rec["at"] = datetime.now().isoformat(timespec="seconds")
        with self.index_file.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def _on_dialog(self, dialog) -> None:
        self.dialogs.append(dialog.message)
        try:
            dialog.accept()
        except Exception:
            pass

    # ----- low level

    def frame(self, timeout: float = 20):
        """The frame that holds the PeopleSoft form (an iframe inside the portal page)."""
        deadline = time.time() + timeout
        while True:
            for fr in self.page.frames:
                try:
                    if "SSS_BROWSE_CATLG" in fr.url and fr.locator('input[name="ICStateNum"]').count():
                        return fr
                except Exception:
                    pass
            if time.time() > deadline:
                raise PSMessage("catalogue frame not found (session expired or page not loaded)")
            time.sleep(0.3)

    def html(self) -> str:
        return self.frame().content()

    def _state(self, fr) -> str:
        try:
            return fr.locator('input[name="ICStateNum"]').first.get_attribute("value", timeout=2000) or ""
        except Exception:
            return ""

    def _alert(self, fr) -> str:
        """Text of a PeopleSoft modal message, dismissed after reading."""
        for f in [fr, *self.page.frames]:
            try:
                box = f.locator("#alertmsg")
                if box.count() and box.first.is_visible():
                    text = re.sub(r"\s+", " ", box.first.inner_text()).strip()
                    for ok in ('[id="#ICOK"]', "input[value='OK']"):
                        try:
                            if f.locator(ok).count():
                                f.locator(ok).first.click(timeout=3000)
                                break
                        except Exception:
                            continue
                    return text
            except Exception:
                continue
        return ""

    def act(self, action: str, until, timeout: float = 40) -> str:
        """Send one PeopleSoft action and wait until ``until(html)`` holds. Returns the html."""
        fr = self.frame()
        before = self._state(fr)
        t0 = time.time()
        try:
            fr.evaluate("a => submitAction_win0(document.win0, a)", action)
        except Exception:
            pass  # the frame often navigates while evaluate returns: that is fine
        deadline = t0 + timeout
        while time.time() < deadline:
            time.sleep(0.25)
            try:
                fr = self.frame(5)
            except PSMessage:
                continue
            if self.dialogs:
                raise PSMessage(f"browser dialog after {action}: {self.dialogs.pop()}")
            alert = self._alert(fr)
            if alert:
                if "not authorized" in alert.lower():
                    raise AuthError(alert)
                raise PSMessage(alert)
            try:
                if fr.locator("#WAIT_win0").first.is_visible():
                    continue
            except Exception:
                pass
            if self._state(fr) == before:
                continue
            try:
                html = fr.content()
            except Exception:
                continue
            if until(html):
                self.timings.append(time.time() - t0)
                time.sleep(self.delay)
                return html
        raise PSMessage(f"timeout after {action}")

    # ----- navigation

    def open_catalog(self) -> str:
        try:
            self.page.goto(CATALOG_URL, wait_until="domcontentloaded", timeout=60_000)
        except Exception:
            pass
        deadline = time.time() + 60
        while time.time() < deadline:
            try:
                html = self.frame(5).content()
                if page_kind(html) == "browse":
                    return html
            except Exception:
                pass
            time.sleep(0.5)
        raise PSMessage("catalogue did not open (logged out or VPN down?)")

    def open_letter(self, letter: str) -> list[dict]:
        self.open_catalog()

        def on_letter(html: str) -> bool:
            if page_kind(html) != "browse":
                return False
            subs = parse_browse(html)
            return all(s["code"].startswith(letter) for s in subs)

        return parse_browse(self.act(f"DERIVED_SSS_BCC_SSR_ALPHANUM_{letter}", on_letter, timeout=30))

    def expand(self, letter: str, subj: dict, reopen: bool = True) -> list[dict]:
        """Courses of ``subj`` (with their current row numbers), opening the letter first if needed."""
        if reopen:
            self.open_letter(letter)

        # Any new list page counts: act() already waited for the server's answer, and a
        # subject can have no courses at all (e.g. AIT), so waiting for rows could hang.
        html = self.act(f"DERIVED_SSS_BCC_SSR_EXPAND_COLLAPS${subj['idx']}", lambda h: page_kind(h) == "browse")
        (self.out / "_browse").mkdir(exist_ok=True)
        (self.out / "_browse" / f"{safe_key(subj['code'], '')}.html").write_text(redact(html), encoding="utf-8")
        return next((s["courses"] for s in parse_browse(html) if s["idx"] == subj["idx"]), [])

    def _current_courses(self, subj: dict) -> list[dict] | None:
        try:
            html = self.html()
        except PSMessage:
            return None
        if page_kind(html) != "browse":
            return None
        s = next((s for s in parse_browse(html) if s["idx"] == subj["idx"] and s["code"] == subj["code"]), None)
        return s["courses"] if s and s["courses"] else None

    def back_to_browse(self) -> None:
        for _ in range(3):
            if page_kind(self.html()) == "browse":
                return
            self.act(RETURN_ACTION, lambda h: page_kind(h) in ("browse", "detail"))
        raise PSMessage("could not return to the course list")

    # ----- one course

    def crawl_course(self, subj: dict, course: dict, key: str) -> dict:
        sdir = self.out / safe_key(subj["code"], "")
        sdir.mkdir(exist_ok=True)
        want = (subj["code"], course["nbr"])

        def is_detail(html: str) -> bool:
            h = parse_heading(_soup(html))
            return page_kind(html) == "detail" and (h["subject"], h["nbr"]) == want

        detail_html = self.act(f"CRSE_TITLE${course['row']}", is_detail)
        (sdir / f"{key}.detail.html").write_text(redact(detail_html), encoding="utf-8")
        rec = {"key": key, "subject": subj["code"], "nbr": course["nbr"], "title": course["title"], "status": "ok"}

        if f'id="{OUTLINE_ACTION}"' not in detail_html:
            rec["outline_error"] = "no outline button"
        else:
            try:
                outline_html = self.act(OUTLINE_ACTION, lambda h: page_kind(h) == "outline")
                (sdir / f"{key}.outline.html").write_text(redact(outline_html), encoding="utf-8")
                self.auth_streak = 0
            except AuthError as e:  # one restricted outline is fine, a run of them means we are a guest
                rec["outline_error"] = f"not authorized: {e}"
                self.auth_streak += 1
            except PSMessage as e:
                rec["outline_error"] = str(e)
        if "outline_error" in rec and not final_no_outline(rec["outline_error"]):
            rec["status"] = "partial"  # detail saved, outline not: the next run tries this course again
        try:
            self.back_to_browse()
        except PSMessage:
            pass  # both pages are saved; the run loop re-opens the course list
        return rec

    # ----- the whole catalogue

    def run(self, letters: str = LETTERS, only: set[str] | None = None, ug_only: bool = False,
            limit: int | None = None) -> dict:
        subjects_file = self.out / "subjects.json"
        names = json.loads(subjects_file.read_text(encoding="utf-8")) if subjects_file.exists() else {}
        stats = {"saved": 0, "skipped": 0, "failed": 0, "no_outline": 0}
        t_start = time.time()
        for letter in letters:
            subs = self.open_letter(letter)
            for s in subs:
                names[s["code"]] = s["name"]
            subjects_file.write_text(json.dumps(names, ensure_ascii=False, indent=1), encoding="utf-8")
            todo = [s for s in subs if not only or s["code"] in only]
            self.log(f"== {letter}: {len(subs)} subjects" + (f", crawling {[s['code'] for s in todo]}" if only else ""))
            for i, subj in enumerate(todo):
                try:
                    courses = self.expand(letter, subj, reopen=i > 0)
                    if not courses:  # make sure it is really empty, not a toggle that closed it
                        courses = self.expand(letter, subj)
                except PSMessage as e:
                    self.log(f"   ! {subj['code']}: could not open its course list ({e}), skipped")
                    self._screenshot(f"subject-{subj['code']}")
                    stats["failed"] += 1
                    continue
                if not courses:
                    self.log(f"   {subj['code']} ({subj['name']}): no courses listed")
                    continue
                seen: dict[str, int] = {}
                plan = []
                for c in courses:  # same number twice (e.g. topics courses) -> AIE6101, AIE6101__2
                    base = safe_key(subj["code"], c["nbr"])
                    seen[base] = seen.get(base, 0) + 1
                    plan.append((c, base if seen[base] == 1 else f"{base}__{seen[base]}"))
                if ug_only:
                    plan = [(c, k) for c, k in plan if c["nbr"][:1] in "1234"]
                left = [(c, k) for c, k in plan if k not in self.done]
                stats["skipped"] += len(plan) - len(left)
                self.log(f"   {subj['code']} ({subj['name']}): {len(plan)} courses, {len(left)} to fetch")
                for pos, (c, key) in enumerate(left):
                    if limit is not None and stats["saved"] >= limit:
                        return self._finish(stats, t_start)
                    current = self._current_courses(subj)
                    if current is None or len(current) != len(courses):
                        current = self.expand(letter, subj)
                    row = next((x for x in current if x["nbr"] == c["nbr"] and x["title"] == c["title"]), None)
                    if row is None:
                        self.log(f"   ! {key}: not in the list any more, skipped")
                        continue
                    t0 = time.time()
                    try:
                        rec = self.crawl_course(subj, {**c, "row": row["row"]}, key)
                    except AuthError:
                        raise
                    except PSMessage as e:
                        stats["failed"] += 1
                        self._record({"key": key, "subject": subj["code"], "nbr": c["nbr"], "status": "failed",
                                      "error": str(e)})
                        self.log(f"   ! {key}: {e}")
                        self._screenshot(key)
                        try:
                            self.expand(letter, subj)
                        except PSMessage:
                            self.open_catalog()
                        continue
                    if self.auth_streak >= 3:
                        raise AuthError(f"3 outlines in a row refused (last: {key})")
                    self._record(rec)
                    self.done.add(key)
                    stats["saved"] += 1
                    if rec.get("outline_error"):
                        stats["no_outline"] += 1
                    note = f"  (outline: {rec['outline_error']})" if rec.get("outline_error") else ""
                    self.log(f"   {key} {c['title'][:50]}  {time.time() - t0:.1f}s  [{pos + 1}/{len(left)}]{note}")
        return self._finish(stats, t_start)

    def _finish(self, stats: dict, t_start: float) -> dict:
        stats["minutes"] = round((time.time() - t_start) / 60, 1)
        return stats

    def _screenshot(self, key: str) -> None:
        d = self.out / "_debug"
        d.mkdir(exist_ok=True)
        try:
            self.page.screenshot(path=str(d / f"{key}.png"))
            (d / f"{key}.html").write_text(redact(self.html()), encoding="utf-8")
        except Exception:
            pass


def launch(p, headless: bool = False, profile: Path = PROFILE_DIR):
    """A browser with its own saved profile: Edge (always on Windows 11), else Chrome, else Playwright's Chromium."""
    kw = dict(user_data_dir=str(profile), headless=headless, viewport={"width": 1300, "height": 900})
    for channel in ("msedge", "chrome", None):
        try:
            return p.chromium.launch_persistent_context(**({"channel": channel} if channel else {}), **kw)
        except Exception as e:
            last = e
    raise RuntimeError(f"no browser could start: {last}\nRun: uv run --extra sis playwright install chromium")


def crawl(letters: str = LETTERS, only: set[str] | None = None, ug_only: bool = False,
          limit: int | None = None, delay: float = 0.5, check: str = "AIE", out_dir: Path = CRAWL_DIR,
          headless: bool = False) -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright is missing. Run once (off VPN):\n"
              "  uv sync --extra sis\n  uv run --extra sis playwright install chromium")
        return 2

    with sync_playwright() as p:
        ctx = launch(p, headless=headless, profile=PROFILE_DIR)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            try:
                page.goto(LOGIN_URL, wait_until="domcontentloaded", timeout=60_000)
            except Exception:
                pass
            print("\nLog in to SIS in the browser window that just opened (skip this if you are already in).")
            input("When you see your SIS home page, press Enter here... ")

            c = Crawler(page, out_dir=out_dir, delay=delay)
            print(f"Already saved: {len(c.done)} courses (they are skipped).")

            # Pre-flight: one outline proves we are logged in as a student, not a guest.
            print(f"Checking that course outlines open (first {check} course)...")
            subj = next((s for s in c.open_letter(check[0]) if s["code"] == check), None)
            if subj:
                first = c.expand(check[0], subj, reopen=False)[0]
                key = safe_key(check, first["nbr"])
                rec = c.crawl_course(subj, first, key)
                if rec.get("outline_error"):
                    print(f"\nSTOP: the outline of {key} did not open: {rec['outline_error']}\n"
                          "If it says 'not authorized', the window is browsing as a guest:\n"
                          "log in through the SSO page and run again.")
                    return 1
                if key not in c.done:
                    c._record(rec)
                    c.done.add(key)
                print("Outlines open. Starting the crawl; the window can stay in the background.\n")

            while True:
                try:
                    stats = c.run(letters=letters, only=only, ug_only=ug_only, limit=limit)
                    break
                except AuthError as e:
                    print(f"\nSTOP: {e}\nLog in again in the window, then run the same command: it resumes.")
                    return 1
                except PSMessage as e:
                    print(f"\n! {e}")
                    ans = input("Session lost? Log in again in the window and press Enter to resume, or type q to quit: ")
                    if ans.strip().lower() == "q":
                        return 1
            print(f"\nDone: {stats}")
            print("Now disconnect the VPN and run:  uv run cuhksz-courses sis parse")
            return 0
        finally:
            try:
                ctx.close()
            except Exception:
                pass
