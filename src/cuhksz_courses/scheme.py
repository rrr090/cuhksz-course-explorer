"""Load data/scheme.json and check it against the study-scheme PDF's course list.

scheme.json is typed in by hand (the rules are too irregular to parse
reliably). This module catches typos: every course in the PDF's course-list
tables (pp. 15-19) must be in scheme.json with the same units, and vice versa.
Text-layout extraction misaligns units in wrapped rows, so we read the ruled
tables with pdfplumber instead.
"""
from __future__ import annotations

import json
import pathlib
import re

CODE = re.compile(r"^[A-Z]{3}\d{4}[A-Z]?$")


def load_scheme(path: pathlib.Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def table_rows(pdf: pathlib.Path, first: int = 15, last: int = 19) -> list[list[str | None]]:
    import pdfplumber

    rows: list[list[str | None]] = []
    with pdfplumber.open(pdf) as doc:
        for page in doc.pages[first - 1 : last]:
            for table in page.extract_tables():
                rows.extend(table)
    return rows


def parse_course_rows(rows: list[list[str | None]]) -> dict[str, int]:
    """Return {code: units} from rows shaped [code, title_en, title_zh, units]."""
    found: dict[str, int] = {}
    for row in rows:
        code = (row[0] or "").strip()
        units = (row[-1] or "").strip()
        if CODE.match(code) and units.isdigit():
            found.setdefault(code, int(units))
    return found


def check_against_pdf(scheme: dict, pdf: pathlib.Path) -> list[str]:
    listed = parse_course_rows(table_rows(pdf))
    problems = []
    for code, units in sorted(listed.items()):
        course = scheme["courses"].get(code)
        if course is None:
            problems.append(f"{code}: in PDF course list but not in scheme.json")
        elif course["units"] != units:
            problems.append(f"{code}: PDF says {units} units, scheme.json says {course['units']}")
    major = {c for c, v in scheme["courses"].items() if "core" not in v and not v.get("slot")}
    for code in sorted(major - listed.keys()):
        problems.append(f"{code}: in scheme.json but not found in the PDF course list")
    return problems
