"""Parse SIS "Enrollment Requirement" text into rules the planner can check.

The detail page's Enrollment Requirement is what SIS enforces at enrolment.
It is free text in a handful of house styles:

    Prerequisite: (MAT1001 or MAT1011); (MAT2040 or MAT2041 or MAT2042)
    1. Prerequisite: MAT1011
    2. Exclusion: MAT1002
    Students must take FIN2010 & (MAT1010 or MAT1001) first.
    Students who have taken MAT2040; MAT2041A; MAT2042 cannot take this course.
    Pre: ENG2001/ENG2001T/(ENL1001; ENL1003)
    {(AIE1001) or [(CSC1001 or CSC1003); (CSC1002 or CSC1004)]} ; (CSC3100 or CSC3200)

Operators, loosest first: ``;`` (and), ``,`` (and), ``or`` / ``/`` (or),
``and`` / ``&`` (and). Brackets of any shape group. A bare number such as
``1003`` or ``2001H`` takes the subject of the code before it.

Output per course (``parse``):
    prereq      CNF: a list of groups, each group a list of alternatives
    coreq       CNF, same shape (may be taken in the same term)
    exclusion   codes that block this course
    notes       clauses with no course rule (GE quotas, "for ECE students")
    check       reasons a human should read the original text
"""
from __future__ import annotations

import re

# Case-sensitive on purpose: "or 1003" must not read as a code "OR1003".
CODE_RE = r"\b[A-Z]{2,5} ?\d{4}[A-Z]{0,2}(?![a-z])"
TOKEN_RE = re.compile(
    rf"(?P<code>{CODE_RE})|(?P<num>\b\d{{4}}[A-Z]{{0,2}}\b)|(?P<op>[;；,，&/]|(?i:\bor\b|\band\b))"
    rf"|(?P<open>[(\[{{（])|(?P<close>[)\]}}）])|(?P<word>[A-Za-z][A-Za-z\-']*)"
)
# Words that carry no logic in a prerequisite clause.
FILLER = {
    "students", "student", "you", "must", "should", "take", "taken", "first", "the", "course", "courses",
    "prerequisite", "prerequisites", "pre", "requisite", "req", "p-req", "pre-req", "pre-requisite",
    "pre-q", "pre-re", "either", "following", "of", "this", "have", "completed", "complete", "successfully",
    "successful", "completion", "is", "are", "required", "for", "to", "be", "able", "who", "in",
    "together", "with", "enrollment", "requirement",
}
EXCL_RE = re.compile(r"exclusion|^ex\b|cannot take|can not take|who (have )?(taken|select|take)", re.I)
COREQ_RE = re.compile(r"co-?req|c-req|corequisite|together with", re.I)
PREREQ_RE = re.compile(r"pre|p-req|must take|should take|prerequisite", re.I)
COUNT_RE = re.compile(r"at least (one|two|three|\d)|maximum of|any (one|two)", re.I)
LABEL_RE = re.compile(r"^[^:：]{0,60}[:：]\s*")
MAX_CNF = 64


def clauses(text: str) -> list[str]:
    """Split on lines and on numbered items ("1.", "2)")."""
    parts = []
    for line in re.split(r"[\r\n]+", text or ""):
        for item in re.split(r"(?:^|\s)\d\s*[.)、]\s*(?=\D)", line):
            parts += re.split(r"(?<=\.)\s+(?=[A-Z][a-z])", item)  # sentences
    return [p.strip(" ;") for p in parts if p.strip(" ;")]


def classify(clause: str) -> str:
    head = clause[:40]
    if COREQ_RE.search(head) or "together with" in clause.lower():
        return "coreq"
    if EXCL_RE.search(clause):
        return "exclusion"
    if PREREQ_RE.search(head):
        return "prereq"
    return "prereq" if re.search(CODE_RE, clause) else "note"


def _base(code: str) -> str:
    """ENG2002B -> ENG2002"""
    return re.match(r"[A-Z]+\d{4}", code).group()


def tokens(text: str) -> tuple[list[tuple[str, str]], list[str]]:
    """Course codes, operators and brackets. Shorthand numbers become full codes."""
    out, unknown, subject = [], [], ""
    text = re.sub(r"([a-z])([A-Z]{2,5} ?\d{4})", r"\1 \2", text)  # "takeMUS4023"
    text = re.sub(r"(\d[A-Z]?)(or|and)\b", r"\1 \2", text)  # "MAT1001or"
    for m in TOKEN_RE.finditer(text):
        kind, val = m.lastgroup, m.group()
        # Letter-suffix shorthand: "ENG2002B/S/H" or "2002 B/S/H" -> ENG2002B, ENG2002S, ENG2002H
        if kind == "word" and re.fullmatch(r"[A-Z]", val) and out and out[-1][0] == "code":
            out[-1] = ("code", _base(out[-1][1]) + val)
            continue
        if kind == "word" and re.fullmatch(r"[A-Z]", val) and len(out) > 1 and out[-1] == ("op", "or") and out[-2][0] == "code":
            out.append(("code", _base(out[-2][1]) + val))
            continue
        kind, val = m.lastgroup, m.group()
        if kind == "code":
            code = val.replace(" ", "").upper()
            subject = re.match(r"[A-Z]+", code).group()
            out.append(("code", code))
        elif kind == "num":
            if subject:
                out.append(("code", subject + val.upper()))
            else:
                unknown.append(val)
        elif kind == "op":
            v = val.lower()
            out.append(("op", {"/": "or", "&": "and", "；": ";", "，": ","}.get(v, v)))
        elif kind in ("open", "close"):
            out.append((kind, val))
        elif val.lower() not in FILLER:
            unknown.append(val)
    return out, unknown


LEVELS = [";", ",", "or", "and"]  # loosest first
KIND = {";": "and", ",": "and", "or": "or", "and": "and"}


def parse_expr(toks: list[tuple[str, str]]):
    """Tokens -> tree: a code string, or ("and"|"or", [children]). None if empty."""
    pos = 0

    def level(i: int):
        nonlocal pos
        if i == len(LEVELS):
            return atom()
        items = [level(i + 1)]
        while pos < len(toks) and toks[pos] == ("op", LEVELS[i]):
            pos += 1
            # ", or X" reads as "or X" (e.g. "A and B, or C and D")
            if LEVELS[i] == "," and pos < len(toks) and toks[pos] == ("op", "or"):
                pos += 1
                rest = level(i)
                left = items[0] if len(items) == 1 else (KIND[","], items)
                return _node("or", [left, rest])
            items.append(level(i + 1))
        return _node(KIND[LEVELS[i]], items)

    def atom():
        nonlocal pos
        if pos >= len(toks):
            return None
        kind, val = toks[pos]
        if kind == "code":
            pos += 1
            return val
        if kind == "open":
            pos += 1
            inner = level(0)
            if pos < len(toks) and toks[pos][0] == "close":
                pos += 1
            return inner
        pos += 1  # stray operator or bracket: skip it
        return atom()

    tree = level(0)
    while pos < len(toks):  # leftovers after an unbalanced close: join with "and"
        if toks[pos][0] == "close":
            pos += 1
            continue
        more = level(0)
        tree = _node("and", [tree, more])
    return tree


def _node(kind: str, items: list):
    items = [x for x in items if x is not None]
    if not items:
        return None
    if len(items) == 1:
        return items[0]
    flat = []
    for x in items:
        flat += x[1] if isinstance(x, tuple) and x[0] == kind else [x]
    return (kind, flat)


def cnf(tree) -> list[list[str]]:
    """Tree -> AND of OR-groups, without duplicates or groups implied by smaller ones."""
    if tree is None:
        return []
    if isinstance(tree, str):
        return [[tree]]
    kind, kids = tree
    parts = [cnf(k) for k in kids]
    if kind == "and":
        groups = [g for p in parts for g in p]
    else:  # or of ANDs: distribute
        groups = [[]]
        for p in parts:
            groups = [g + h for g in groups for h in p]
            if len(groups) > MAX_CNF:
                raise ValueError("requirement too large to expand")
    out = []
    for g in groups:
        g = list(dict.fromkeys(g))
        if g not in out:
            out.append(g)
    # drop a group that is a superset of another (it is always satisfied when the smaller one is)
    return [g for g in out if not any(set(h) < set(g) for h in out)]


def codes_in(text: str) -> list[str]:
    toks, _ = tokens(text)
    return list(dict.fromkeys(v for k, v in toks if k == "code"))


def parse(text: str, self_code: str = "") -> dict:
    res = {"prereq": [], "coreq": [], "exclusion": [], "notes": [], "check": []}
    for clause in clauses(text):
        kind = classify(clause)
        if kind == "note" or COUNT_RE.search(clause):
            res["notes"].append(clause)
            if re.search(CODE_RE, clause) and not re.search(r"maximum of", clause, re.I):
                res["check"].append(f"rule not parsed: {clause[:80]}")
            continue
        if kind == "exclusion":
            res["exclusion"] += [c for c in codes_in(clause) if c != self_code and c not in res["exclusion"]]
            continue
        body = LABEL_RE.sub("", clause) if LABEL_RE.match(clause) else clause
        toks, unknown = tokens(body)
        try:
            groups = cnf(parse_expr(toks))
        except ValueError as e:
            res["check"].append(str(e))
            groups = []
        groups = [g for g in groups if self_code not in g]
        if unknown:
            res["check"].append(f"words ignored: {' '.join(unknown[:8])}")
        res[kind] += [g for g in groups if g not in res[kind]]
    return res


# ---------------------------------------------------------------- catalogue -> requirements


def latest_dir(root) -> "Path":
    """Newest dated SIS snapshot folder (data/sis/YYYY-MM-DD/), else data/sis/ itself."""
    from pathlib import Path

    base = Path(root) / "data" / "sis"
    dated = sorted(p for p in base.glob("????-??-??") if (p / "catalog.json").exists())
    return dated[-1] if dated else base


def by_code(catalog: dict) -> dict[str, dict]:
    """catalog.json courses keyed by course code; an undergraduate row wins over others."""
    out: dict[str, dict] = {}
    for c in catalog["courses"].values():
        code = c["code"]
        if code not in out or (c.get("career", "").startswith("Under") and not out[code].get("career", "").startswith("Under")):
            out[code] = c
    return out


def requirements(catalog: dict) -> dict[str, dict]:
    return {code: {"text": c.get("enrollment_requirement", ""), **parse(c.get("enrollment_requirement", ""), code)}
            for code, c in sorted(by_code(catalog).items())}


def write_requirements(folder) -> tuple["Path", dict]:
    import json
    from pathlib import Path

    folder = Path(folder)
    catalog = json.loads((folder / "catalog.json").read_text(encoding="utf-8"))
    reqs = requirements(catalog)
    out = folder / "requirements.json"
    out.write_text(json.dumps(reqs, ensure_ascii=False, indent=1), encoding="utf-8")
    return out, reqs
