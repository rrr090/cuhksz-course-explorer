"""A tiny stand-in for CUHK-SZ's PeopleSoft Class Search, to run the real crawler in a real browser.

    python tests/mock_class_search.py 8765 [text] [nbr-ignored]

Behaviour copied from the real pages saved on 2026-11-29: one form posted back with
ICAction; a state number that moves on every answer; the term AND subject dropdowns
post back on change (answers come slowly, as on SIS); "show open classes only" ticked
by default; "Select at least 2 search criteria" (open-only counts as one) shown as a
browser alert; "exceeds the maximum" for a big subject; "no results" for an empty one;
a ">50 classes, continue?" page; results that show at most 3 sections per course until
"View All Sections" is pressed; the CUHK-SZ result ids (DERIVED_CLSRCH_SSR_CLASSNAME_LONG).

``nbr-ignored``: "course number <= 5" does not count as a criterion, so the crawler
has to fall back to searching career by career.
"""
from __future__ import annotations

import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

TERMS = {"2610": "2026-27 Term 1", "2620": "2026-27 Term 2"}
SUBJECTS = ["AIE", "BIG", "EMPTY"]
CAREERS = {"UG": "Undergraduate", "TPG": "Postgraduate Taught"}
URL = "/psp/csprd/EMPLOYEE/HRMS/c/SA_LEARNER_SERVICES.CLASS_SEARCH.GBL"
SUBJECT_TEXT = False  # True: the subject is a text box with a lookup (as on some Campus Solutions sites)
NBR_COUNTS = True  # False: a course number with ">=" does not count towards the 2 criteria
DELAY = 0.0  # seconds before each answer (the crawler must wait for SIS, not race it)


def sections(term: str, subject: str):
    """[(nbr, title, career, [(class_nbr, section, daytimes, rooms, instr, status)])]"""
    if subject == "AIE":
        return [("1001", f"Introduction to AI Programming ({TERMS[term]})", "UG", [
            ("1101", "L01-LEC", ["MoWe 10:30 - 11:50"], ["TB 101"], "Ada Lovelace", "Open"),
            ("1102", "T01-TUT", ["Fr 13:30 - 14:20"], ["TB 102"], "Staff", "Closed"),
            ("1103", "L02-LEC", ["TuTh 08:30 - 09:50"], ["TB 103"], "Grace Hopper", "Open"),
            ("1104", "T02-TUT", ["Mo 18:00 - 18:50", "We 18:00 - 18:50"], ["TB 104", "TB 105"], "Staff", "Open")]),
            ("2001", "Introduction to Cognitive Science", "UG", [
            ("1201", "L01-LEC", ["TuTh 15:30 - 16:50"], ["TD 201"], "Alan Turing", "Wait List")])]
    if subject == "BIG":
        return [(f"{d}00{i}", f"Big course {d}{i}", "UG" if d != "5" else "TPG",
                 [(f"9{d}{i}", "L01-LEC", ["Mo 08:30 - 09:20"], ["R1"], "X", "Open")])
                for d in "1235" for i in range(2)]
    return []


class State:
    n = 0
    term = "2610"
    form: dict = {}
    pending: tuple | None = None  # results waiting behind the >50 prompt
    shown: tuple | None = None  # the search the results page shows
    expanded: set = set()


def page(body: str, alert: str = "") -> bytes:
    State.n += 1
    script = f"<script>window.addEventListener('load', () => alert({alert!r}));</script>" if alert else ""
    return f"""<!doctype html><html><body><form name="win0" method="post" action="{URL}">
<input type="hidden" name="ICStateNum" value="{State.n}"><input type="hidden" name="ICAction" value="">
<div id="WAIT_win0" style="display:none">Processing</div>{body}</form>
<script>function submitAction_win0(f, a) {{ f.ICAction.value = a; f.submit(); }}</script>{script}</body></html>""".encode()


def form(message: str = "", alert: str = "") -> bytes:
    f = State.form
    terms = "".join(f'<option value="{k}"{" selected" if k == State.term else ""}>{v}</option>' for k, v in TERMS.items())
    subs = "".join(f'<option value="{s}"{" selected" if f.get("subject") == s else ""}>{s}</option>' for s in SUBJECTS)
    cars = "".join(f'<option value="{k}"{" selected" if f.get("career") == k else ""}>{v}</option>' for k, v in CAREERS.items())
    ops = "".join(f'<option value="{v}"{" selected" if f.get("op", "E") == v else ""}>{l}</option>'
                  for v, l in [("C", "contains"), ("G", "greater than or equal to"), ("E", "is exactly"), ("T", "less than or equal to")])
    msg = (f'<div id="win0divDERIVED_CLSMSG_ERROR_TEXT"><span id="DERIVED_CLSMSG_ERROR_TEXT" class="SSSMSGWARNINGTEXT">'
           f'{message}</span></div>') if message else ""  # as on CUHK-SZ (2026-12-02)
    post = 'onchange="addchg_win0(this);submitAction_win0(this.form,this.id);"'
    subject_field = (f'<input type="text" id="SSR_CLSRCH_WRK_SUBJECT$0" name="SSR_CLSRCH_WRK_SUBJECT$0" value="{f.get("subject", "")}">'
                     if SUBJECT_TEXT else
                     f'<select id="SSR_CLSRCH_WRK_SUBJECT$0" name="SSR_CLSRCH_WRK_SUBJECT$0" {post}><option value=""></option>{subs}</select>')
    return page(f"""{msg}<span class="PAPAGEINSTRUCTIONS">Select at least 2 search criteria.  Click Search to view your search results.</span>
<select id="CLASS_SRCH_WRK2_STRM$35$" name="CLASS_SRCH_WRK2_STRM$35$" {post}>{terms}</select>
{subject_field}
<select id="SSR_CLSRCH_WRK_SSR_EXACT_MATCH1$1" name="SSR_CLSRCH_WRK_SSR_EXACT_MATCH1$1" onchange="addchg_win0(this);">{ops}</select>
<input type="text" id="SSR_CLSRCH_WRK_CATALOG_NBR$1" name="SSR_CLSRCH_WRK_CATALOG_NBR$1" value="{f.get("nbr", "")}">
<select id="SSR_CLSRCH_WRK_ACAD_CAREER$2" name="SSR_CLSRCH_WRK_ACAD_CAREER$2" onchange="addchg_win0(this);"><option value=""></option>{cars}</select>
<input type="checkbox" id="SSR_CLSRCH_WRK_SSR_OPEN_ONLY$3" name="SSR_CLSRCH_WRK_SSR_OPEN_ONLY$3" value="Y" checked>
<a id="CLASS_SRCH_WRK2_SSR_PB_CLASS_SRCH" href="javascript:submitAction_win0(document.win0,'CLASS_SRCH_WRK2_SSR_PB_CLASS_SRCH')">Search</a>
<script>function addchg_win0() {{}}</script>""", alert)


def matches(nbr: str, op: str, value: str) -> bool:
    if not value:
        return True
    return {"E": nbr == value, "G": nbr >= value, "T": nbr <= value, "C": value in nbr}.get(op, True)


def found(subject: str, career: str, op: str, value: str) -> list:
    return [s for s in sections(State.term, subject) if matches(s[0], op, value) and (not career or s[2] == career)]


def results(subject: str, career: str = "", op: str = "E", value: str = "", open_only: bool = False) -> bytes:
    State.shown = (subject, career, op, value, open_only)
    out = [f'<span id="DERIVED_CLSRCH_SSS_PAGE_KEYDESCR">CUHK(SZ) | {TERMS[State.term]}</span>'
           f'<span id="DERIVED_SSTSNAV_PERSON_NAME">Test STUDENT</span>']
    j = m = 0
    for i, (nbr, title, _car, secs) in enumerate(found(subject, career, op, value)):
        out.append(f'<div id="DERIVED_CLSRCH_DESCR200${i}">{subject}&nbsp; {nbr} - {title}</div>')
        secs = [s for s in secs if not open_only or s[5] == "Open"]
        shown = secs if i in State.expanded else secs[:3]
        if len(shown) < len(secs):
            out.append(f'<a id="$ICField106$hviewall${i}" href="#">View All Sections</a> First 1-3 of {len(secs)}')
        elif len(secs) > 3:  # pressed: SIS keeps the link, renamed
            out.append(f'<a id="$ICField106$hviewall${i}" href="#">View 3</a>')
        # As on the real page: section ids count every section, hidden ones too (so shown ones have gaps);
        # meeting cells have their own running number m, inside rows named after the section.
        for k, (cn, sec, times, rooms, instr, status) in enumerate(secs):
            if k < len(shown):
                mrows = ""
                for r, t in enumerate(times):
                    mrows += (f'<tr id="trSSR_CLSRCH_MTG1${j + k}_row{r + 1}"><td><span id="MTG_DAYTIME${m}">{t}</span></td>'
                              f'<td><span id="MTG_ROOM${m}">{rooms[r]}</span></td><td><span id="MTG_INSTR${m}">{instr}</span></td>'
                              f'<td><span id="MTG_TOPIC${m}">2027.01.11 - 2027.05.08</span></td></tr>')
                    m += 1
                out.append(f'<a id="DERIVED_CLSRCH_SSR_CLASSNAME_LONG${j + k}">{sec}({cn})</a>'
                           f'<span id="SSR_CLS_DTL_WRK_ENRL_TOT${j + k}">95</span><span id="SSR_CLS_DTL_WRK_ENRL_CAP${j + k}">110</span>'
                           f'<span id="PSXLATITEM_XLATSHORTNAME${j + k}">Regular</span>'
                           f'<div id="win0divDERIVED_CLSRCH_SSR_STATUS_LONG${j + k}"><img alt="{status}" src="x.gif"></div>'
                           f'<table>{mrows}</table>')
        j += len(secs) + 1
    return page("".join(out) + '<a id="CLASS_SRCH_WRK2_SSR_PB_MODIFY" href="#">Modify Search</a>')


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body: bytes):
        time.sleep(DELAY)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        State.form = {}
        self.send(form())

    def do_POST(self):
        data = {k: v[0] for k, v in parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode(),
                                             keep_blank_values=True).items()}
        action = data.get("ICAction", "")
        if action.startswith("$ICField106$hviewall$") and State.shown:
            State.expanded.add(int(action.rsplit("$", 1)[1]))
            return self.send(results(*State.shown))
        subject = data.get("SSR_CLSRCH_WRK_SUBJECT$0", "").strip().upper()
        value = data.get("SSR_CLSRCH_WRK_CATALOG_NBR$1", "").strip()
        op = data.get("SSR_CLSRCH_WRK_SSR_EXACT_MATCH1$1", "E")
        career = data.get("SSR_CLSRCH_WRK_ACAD_CAREER$2", "")
        open_only = data.get("SSR_CLSRCH_WRK_SSR_OPEN_ONLY$3") == "Y"
        State.form = {"subject": subject, "career": career, "op": op, "nbr": value}
        if action.startswith("CLASS_SRCH_WRK2_STRM"):
            State.term = data.get("CLASS_SRCH_WRK2_STRM$35$", State.term)
            return self.send(form())
        if action.startswith("SSR_CLSRCH_WRK_SUBJECT"):
            return self.send(form())
        if action == "CLASS_SRCH_WRK2_SSR_PB_CLASS_SRCH":
            State.expanded = set()
            n = bool(subject) + open_only + bool(career) + bool(value and (NBR_COUNTS or op == "E"))
            if n < 2:
                return self.send(form(alert="Select at least 2 search criteria. (14640,30)"))
            if SUBJECT_TEXT and subject not in SUBJECTS:
                return self.send(form("Invalid value -- press the prompt button or hyperlink for a list of valid values."))
            hits = found(subject, career, op, value)
            if subject == "BIG" and len(hits) > 3:
                return self.send(form("Your search will exceed the maximum limit of 200 sections. Specify additional criteria."))
            if not hits:
                return self.send(form("The search returns no results that match the criteria specified."))
            if subject == "AIE":  # the ">50 classes" confirmation
                State.pending = (subject, career, op, value, open_only)
                return self.send(page('<div id="DERIVED_SSE_DSP_SSR_MSG_TEXT">This search will return more than 50 classes. Continue?</div>'
                                      '<span class="CLASS_SRCH">x</span><a id="#ICSave" href="#">OK</a>'))
            return self.send(results(subject, career, op, value, open_only))
        if action == "#ICSave" and State.pending:
            pending, State.pending = State.pending, None
            return self.send(results(*pending))
        self.send(form())


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    SUBJECT_TEXT = "text" in sys.argv[2:]
    NBR_COUNTS = "nbr-ignored" not in sys.argv[2:]
    DELAY = 0.8
    print(f"mock Class Search on http://127.0.0.1:{port}{URL}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
