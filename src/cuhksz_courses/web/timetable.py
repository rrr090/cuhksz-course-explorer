"""Class times for the timetable page.

Read from the newest SIS snapshot: `classes.json` (made by `sis classes parse`) or, in the
deploy bundle, the slim `timetable.json` that `bundle` writes from it.

Only one term is served. Until the coming term's undergraduate classes are visible in SIS,
that is a past term (TERM), and SAMPLE=True makes the page say on every screen that the
times are last year's and only for trying the planner. When the real term is crawled,
set TERM to it and SAMPLE to False.

Kept per section: class number, section name, component and meetings (day, start, end,
room). Left out: instructors (tutors are often students), enrolment counts and status,
which mean nothing a year later.
"""
from __future__ import annotations

import json
from pathlib import Path

from cuhksz_courses.sis_reqs import latest_dir

TERM = "2025-26_Term_2"
SAMPLE = True
FILE = "timetable.json"


def _meetings(section: dict) -> list[list]:
    """[day, start, end, room] per distinct time; a lab split over two rooms is one meeting."""
    out: dict[tuple, list] = {}
    for m in section.get("meetings") or []:
        key = (m["day"], m["start"], m["end"])
        room = (m.get("room") or "").strip()
        if key not in out:
            out[key] = [*key, room]
        elif room and room not in out[key][3].split(" / "):
            out[key][3] = f"{out[key][3]} / {room}" if out[key][3] else room
    return sorted(out.values())


def build(classes: dict, term: str = TERM, sample: bool = SAMPLE) -> dict | None:
    t = (classes.get("terms") or {}).get(term)
    if not t:
        return None
    courses = {}
    for code, c in sorted((t.get("courses") or {}).items()):
        sections = [{"nbr": s["class_nbr"], "sec": s["section"], "comp": s.get("component") or s["section"].split("-")[-1],
                     "m": _meetings(s)} for s in c.get("sections") or []]
        if sections:
            courses[code] = {"title": c.get("title", ""), "sections": sections}
    return {"term": t.get("label") or term.replace("_", " "), "term_key": term, "sample": sample,
            "parsed_at": (classes.get("parsed_at") or "")[:10], "courses": courses}


def load(root: Path) -> dict | None:
    folder = latest_dir(root)
    if (folder / "classes.json").exists():
        return build(json.loads((folder / "classes.json").read_text(encoding="utf-8")))
    if (folder / FILE).exists():
        return json.loads((folder / FILE).read_text(encoding="utf-8"))
    return None
