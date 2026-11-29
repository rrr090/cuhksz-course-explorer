"""A tiny stand-in for PeopleSoft Class Search, to run the real crawler in a real browser off VPN.

    python tests/mock_class_search.py 8765

Behaviour copied from Campus Solutions: one form posted back with ICAction, a state
number that moves on every answer, "show open classes only" ticked by default, a
term change that reloads the form, "exceeds the maximum" for a big subject, "no
results" for an empty one, and a ">50 classes, continue?" confirmation page.
"""
from __future__ import annotations

import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

TERMS = {"2610": "2026-27 Term 1", "2620": "2026-27 Term 2"}
SUBJECTS = ["AIE", "BIG", "EMPTY"]
URL = "/psp/csprd/EMPLOYEE/HRMS/c/SA_LEARNER_SERVICES.CLASS_SEARCH.GBL"
SUBJECT_TEXT = False  # True: the subject is a text box with a lookup (as on some Campus Solutions sites)


def sections(term: str, subject: str):
    """(nbr, title, [(class_nbr, section, daytime, room, instr, status)])"""
    if subject == "AIE":
        return [("1001", f"Introduction to AI Programming ({TERMS[term]})", [
            ("1101", "L01-LEC(1101)", "MoWe 10:30AM - 11:50AM", "TB 101", "Ada Lovelace", "Open"),
            ("1102", "T01-TUT(1102)", "Fr 1:30PM - 2:20PM", "TB 102", "Staff", "Closed")]),
            ("2001", "Introduction to Cognitive Science", [
            ("1201", "L01-LEC(1201)", "TuTh 3:30PM - 4:50PM", "TD 201", "Alan Turing", "Wait List")])]
    if subject == "BIG":
        return [(f"{d}00{i}", f"Big course {d}{i}", [(f"9{d}{i}", "L01-LEC", "Mo 8:30AM - 9:20AM", "R1", "X", "Open")])
                for d in "123" for i in range(2)]
    return []


class State:
    n = 0
    term = "2610"
    form: dict = {}
    pending: str | None = None  # results waiting behind the >50 prompt


def page(body: str) -> bytes:
    State.n += 1
    return f"""<!doctype html><html><body><form name="win0" method="post" action="{URL}">
<input type="hidden" name="ICStateNum" value="{State.n}"><input type="hidden" name="ICAction" value="">
<div id="WAIT_win0" style="display:none">Processing</div>{body}</form>
<script>function submitAction_win0(f, a) {{ f.ICAction.value = a; f.submit(); }}</script></body></html>""".encode()


def form(message: str = "") -> bytes:
    f = State.form
    terms = "".join(f'<option value="{k}"{" selected" if k == State.term else ""}>{v}</option>' for k, v in TERMS.items())
    subs = "".join(f'<option value="{s}"{" selected" if f.get("subject") == s else ""}>{s}</option>' for s in SUBJECTS)
    ops = "".join(f'<option value="{v}">{l}</option>' for v, l in [("E", "is exactly"), ("C", "contains"), ("B", "begins with")])
    msg = f'<div id="DERIVED_CLSSRCH_ERROR_TEXT">{message}</div>' if message else ""
    subject_field = (f'<input type="text" id="SSR_CLSRCH_WRK_SUBJECT$0" name="SSR_CLSRCH_WRK_SUBJECT$0" value="{f.get("subject", "")}">'
                     if SUBJECT_TEXT else
                     f'<select id="SSR_CLSRCH_WRK_SUBJECT_SRCH$0" name="SSR_CLSRCH_WRK_SUBJECT_SRCH$0"><option value=""></option>{subs}</select>')
    return page(f"""{msg}
<select id="CLASS_SRCH_WRK2_STRM$35$" name="CLASS_SRCH_WRK2_STRM$35$" onchange="submitAction_win0(document.win0, this.id)">{terms}</select>
{subject_field}
<select id="SSR_CLSRCH_WRK_ACAD_CAREER$2" name="SSR_CLSRCH_WRK_ACAD_CAREER$2"><option value=""></option><option value="UGRD">Undergraduate</option></select>
<select id="SSR_CLSRCH_WRK_SSR_EXACT_MATCH1$1" name="SSR_CLSRCH_WRK_SSR_EXACT_MATCH1$1">{ops}</select>
<input type="text" id="SSR_CLSRCH_WRK_CATALOG_NBR$1" name="SSR_CLSRCH_WRK_CATALOG_NBR$1" value="">
<input type="checkbox" id="SSR_CLSRCH_WRK_SSR_OPEN_ONLY$3" name="SSR_CLSRCH_WRK_SSR_OPEN_ONLY$3" value="Y" checked>
<a id="CLASS_SRCH_WRK2_SSR_PB_CLASS_SRCH" href="javascript:submitAction_win0(document.win0,'CLASS_SRCH_WRK2_SSR_PB_CLASS_SRCH')">Search</a>""")


def results(subject: str, prefix: str, open_only: bool) -> bytes:
    out, j = [], 0
    for i, (nbr, title, secs) in enumerate(s for s in sections(State.term, subject) if s[0].startswith(prefix)):
        out.append(f'<div id="DERIVED_CLSRCH_DESCR200${i}">{subject}&nbsp; {nbr} - {title}</div>')
        for cn, sec, dt, room, instr, status in secs:
            if open_only and status != "Open":
                continue
            out.append(f'<a id="MTG_CLASS_NBR${j}">{cn}</a><span id="MTG_CLASSNAME${j}">{sec}<br>Regular</span>'
                       f'<span id="MTG_DAYTIME${j}">{dt}</span><span id="MTG_ROOM${j}">{room}</span>'
                       f'<span id="MTG_INSTR${j}">{instr}</span><span id="MTG_TOPIC${j}">2027/01/11 - 2027/05/08</span>'
                       f'<div id="win0divDERIVED_CLSRCH_SSR_STATUS_LONG${j}"><img alt="{status}" src="x.gif"></div>')
            j += 1
    return page("".join(out) + '<a id="CLASS_SRCH_WRK2_SSR_PB_MODIFY" href="#">Modify Search</a>')


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body: bytes):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        State.form = {}
        self.send(form())

    def do_POST(self):
        data = {k: v[0] for k, v in parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode()).items()}
        action = data.get("ICAction", "")
        subject = data.get("SSR_CLSRCH_WRK_SUBJECT$0" if SUBJECT_TEXT else "SSR_CLSRCH_WRK_SUBJECT_SRCH$0", "").strip().upper()
        prefix = data.get("SSR_CLSRCH_WRK_CATALOG_NBR$1", "")
        open_only = data.get("SSR_CLSRCH_WRK_SSR_OPEN_ONLY$3") == "Y"
        State.form = {"subject": subject}
        if action.startswith("CLASS_SRCH_WRK2_STRM"):
            State.term = data.get("CLASS_SRCH_WRK2_STRM$35$", State.term)
            return self.send(form())
        if action == "CLASS_SRCH_WRK2_SSR_PB_CLASS_SRCH":
            if subject == "BIG" and not prefix:
                return self.send(form("Your search will exceed the maximum limit of 200 sections. Specify additional criteria."))
            if SUBJECT_TEXT and subject not in SUBJECTS:
                return self.send(form("Invalid value -- press the prompt button or hyperlink for a list of valid values."))
            if not any(s[0].startswith(prefix) for s in sections(State.term, subject)):
                return self.send(form("The search returns no results that match the criteria specified."))
            if subject == "AIE":  # the ">50 classes" confirmation
                State.pending = (subject, prefix, open_only)
                return self.send(page('<div id="DERIVED_SSE_DSP_SSR_MSG_TEXT">This search will return more than 50 classes. Continue?</div>'
                                      '<span class="CLASS_SRCH">x</span><a id="#ICSave" href="#">OK</a>'))
            return self.send(results(subject, prefix, open_only))
        if action == "#ICSave" and State.pending:
            s, p, o = State.pending
            State.pending = None
            return self.send(results(s, p, o))
        if action == "CLASS_SRCH_WRK2_SSR_PB_MODIFY":
            return self.send(form())
        self.send(form())


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    SUBJECT_TEXT = "text" in sys.argv[2:]
    print(f"mock Class Search on http://127.0.0.1:{port}{URL}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
