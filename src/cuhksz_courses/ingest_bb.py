"""Parse the Blackboard catalogue dump into per-course offering history.

The dump is collected in the owner's logged-in browser tab and sent to `cuhksz-courses receive`
(the collector code is not in this repository: it only ever reads the owner's own Blackboard)
and saved as data/bb/catalog.json:

    {"collected": iso, "terms": {"_426_1": "2610UG", ...},
     "courses": {"DDA4220": [{"courseId", "name", "term", "available", "created"}, ...]}}

Blackboard term names look like "2610UG": academic year 2026-27, term 1.
The term digits are 10 (T1), 20 (T2) and 50 (summer). Only undergraduate
("UG") terms are kept. Blackboard gives no descriptions for these courses,
only which terms they ran in.
"""
from __future__ import annotations

import json
import pathlib
import re
from collections import Counter

TERM = re.compile(r"^(\d{2})([125])0UG$")
SUMMER = 3  # internal term number for the summer session


def parse_term(name: str | None) -> tuple[int, int] | None:
    """'2610UG' -> (2026, 1), meaning academic year 2026-27, term 1. Summer ('2450UG') -> (2024, 3)."""
    m = TERM.match(name or "")
    if not m:
        return None
    term = int(m.group(2))
    return 2000 + int(m.group(1)), SUMMER if term == 5 else term


def term_label(year: int, term: int) -> str:
    return f"{year}-{str(year + 1)[2:]} {'Summer' if term == SUMMER else f'T{term}'}"


def offerings(entries: list[dict]) -> dict:
    """Summarise one course's Blackboard entries."""
    runs: Counter[tuple[int, int]] = Counter()
    cross_listed = set()
    for e in entries:
        t = parse_term(e.get("term"))
        if not t:
            continue
        runs[t] += 1
        cid = e.get("courseId", "")
        if "_" in cid:  # e.g. DDA4220_MDS5122_AIR5011_...: shared shell with postgraduate codes
            cross_listed.update(p for p in cid.split("_")[1:] if re.match(r"^[A-Z]{3}\d{4}", p))
    terms = sorted(runs)
    term_numbers = Counter(t for _, t in terms)
    return {
        "runs": [{"label": term_label(*t), "year": t[0], "term": t[1], "shells": runs[t]} for t in terms],
        "usual_terms": sorted(term_numbers),
        "latest": term_label(*terms[-1]) if terms else None,
        "first_seen": term_label(*terms[0]) if terms else None,
        "cross_listed": sorted(c[:7] for c in cross_listed),
    }


def ingest(path: pathlib.Path) -> dict[str, dict]:
    dump = json.loads(path.read_text(encoding="utf-8"))
    return {code: offerings(entries) for code, entries in dump["courses"].items()}
