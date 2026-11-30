"""Whole-catalogue insights: prerequisite graph, assessment and workload, topic overlap.

Everything is computed from the SIS records the web server already holds
(``Catalog.full``), once, on first use. Pure functions, no I/O.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

from cuhksz_courses.web.advisor import tokens

# ---------------------------------------------------------------- assessment and workload

# Order matters: the first group whose pattern matches a component name wins.
MIX_GROUPS = [
    ("final", re.compile(r"\bfinal\b(?!.*\b(project|paper|report|essay|presentation|portfolio|assignment|performance|work)\b)"
                         r"|end[- ]of[- ](term|semester) (exam|test)|期末(考试|测试)?$")),
    ("midterm", re.compile(r"\bmid[- ]?term\b(?!.*\b(project|paper|report|essay|presentation|assignment)\b)|期中")),
    ("tests", re.compile(r"\b(quiz|quizzes|test|tests|exam|exams|examination|examinations|dictation)\b|测验|考试|测试")),
    ("project", re.compile(r"\b(project|projects|paper|papers|report|reports|essay|essays|proposal|thesis|portfolio|"
                           r"case|research|writing|capstone|design|prototype)\b|论文|报告|项目")),
    ("homework", re.compile(r"\b(assignment|assignments|homework|homeworks|exercise|exercises|problem sets?|lab|labs|"
                            r"laboratory|coursework|practice|worksheet|tutorials?|continu\w* assessments?|composition)\b|作业|练习")),
    ("presentation", re.compile(r"\b(presentation|presentations|oral|debate|demo|performance|recital|showcase)\b|展示|汇报")),
    ("participation", re.compile(r"\b(participation|attendance|engagement|discussion|in-class|peer|contribution|attitude|"
                                 r"progress|performance|classwork|classroom work|professionalism|journal)\b|出勤|参与|课堂")),
]
MIX_KEYS = [k for k, _ in MIX_GROUPS] + ["other"]
CONTACT = re.compile(r"lecture|tutorial|seminar|lab|practical|practice|studio|class|workshop|coaching|demonstration|"
                     r"rehearsal|discussion|field|讲授|讲课|辅导|实验|研讨", re.I)
NOT_CONTACT = re.compile(r"read|assignment|self|independent|exam|homework|preparation|review|research work", re.I)


def assessment_group(component: str) -> str:
    name = (component or "").strip().lower()
    for key, pat in MIX_GROUPS:
        if pat.search(name):
            return key
    return "other"


def _num(x) -> float | None:
    if isinstance(x, (int, float)):
        return float(x)
    try:
        return float(str(x).replace(",", ".").replace("%", ""))
    except ValueError:
        return None


TERM_WEEKS = 14


def weekly_hours(hours: float, units) -> tuple[float | None, bool]:
    """SIS asks for hours per week, but many outlines give the term total (PE: "Practice 12"; MED: 480).
    More than 4 hours a week per unit is read as a term total over 14 teaching weeks; still too many
    (clinical rotations, internships) means we do not know. Returns (hours a week, was a term total)."""
    if not hours:
        return None, False
    cap = 4 * max(float(units or 3), 1.0)
    if hours <= cap:
        return hours, False
    weekly = hours / TERM_WEEKS
    return (weekly, True) if weekly <= cap else (None, False)


def workload(rec: dict) -> dict | None:
    """Assessment mix in percent (normalised to 100) and weekly contact hours, from a course outline."""
    o = rec.get("outline") or {}
    parts = [(a.get("component", ""), _num(a.get("weight"))) for a in o.get("assessment") or []]
    parts = [(c, w) for c, w in parts if w and w > 0]
    if not parts:
        return None
    total = sum(w for _, w in parts)
    mix = dict.fromkeys(MIX_KEYS, 0.0)
    for comp, w in parts:
        mix[assessment_group(comp)] += 100 * w / total
    mix = {k: round(v, 1) for k, v in mix.items() if v}
    contact = 0.0
    for row in o.get("hours_per_week") or []:
        act, hrs = row.get("activity") or "", _num(row.get("hours"))
        if hrs and CONTACT.search(act) and not NOT_CONTACT.search(act):
            contact += hrs
    contact, per_term = weekly_hours(contact, rec.get("units"))
    return {
        "mix": mix,
        "exams": round(mix.get("final", 0) + mix.get("midterm", 0) + mix.get("tests", 0), 1),
        "final": mix.get("final", 0.0),
        "contact": round(contact, 1) if contact else None,
        "contact_from_term": per_term,
        "components": len(parts),
        "language": (o.get("language") or "").strip(),
        "unnormalised": round(total) != 100,
    }


def school_summary(records: dict[str, dict], facts: dict[str, dict]) -> list[dict]:
    by: dict[str, list[dict]] = defaultdict(list)
    for code, f in facts.items():
        if f.get("mix"):
            by[records[code].get("school") or "Other"].append(f)
    out = []
    for school, rows in by.items():
        if len(rows) < 5:
            continue
        mean = {k: round(sum(r["mix"].get(k, 0) for r in rows) / len(rows), 1) for k in MIX_KEYS}
        hours = sorted(r["contact"] for r in rows if r.get("contact"))
        out.append({"school": school, "courses": len(rows), "mix": mean,
                    "no_final": round(100 * sum(1 for r in rows if not r["final"]) / len(rows)),
                    "contact_median": hours[len(hours) // 2] if hours else None})
    return sorted(out, key=lambda s: -s["courses"])


# ---------------------------------------------------------------- prerequisite graph


def prereq_graph(records: dict[str, dict]) -> dict:
    """Unlock counts, chain depth, longest chains and references to codes that are not in the catalogue."""
    groups = {code: [list(g) for g in (r.get("prereq") or []) if g] for code, r in records.items()}
    unlocks: dict[str, set[str]] = defaultdict(set)
    missing: dict[str, set[str]] = defaultdict(set)
    for code, gs in groups.items():
        for g in gs:
            for x in g:
                unlocks[x].add(code)
                if x not in records:
                    missing[x].add(code)

    reach: dict[str, int] = {}
    for start in unlocks:
        seen, todo = set(), [start]
        while todo:
            for nxt in unlocks.get(todo.pop(), ()):
                if nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
        seen.discard(start)
        reach[start] = len(seen)

    depth: dict[str, int] = {}
    best: dict[str, list[str]] = {}  # the shortest way through each group, deepest group first

    def visit(code: str, stack: frozenset) -> int:
        if code in depth:
            return depth[code]
        if code in stack:
            return 0
        gs = groups.get(code) or []
        if not gs:
            depth[code] = 0
            return 0
        worst, path = -1, []
        for g in gs:
            real = [x for x in g if x in records]  # a code SIS does not list is no shortcut
            if not real:
                continue
            d, pick = min((visit(x, stack | {code}), x) for x in real)
            if d > worst:
                worst, path = d, [pick]
        if worst < 0:  # only codes SIS does not list
            depth[code] = 0
            return 0
        depth[code] = worst + 1
        best[code] = path
        return depth[code]

    for code in records:
        visit(code, frozenset())

    def chain(code: str) -> list[str]:
        out = [code]
        while best.get(out[-1]):
            nxt = best[out[-1]][0]
            if nxt in out:
                break
            out.append(nxt)
        return out[::-1]

    deepest = sorted(((d, c) for c, d in depth.items() if d >= 3), key=lambda x: (-x[0], x[1]))
    chains, seen_ends = [], set()
    for d, code in deepest:
        path = chain(code)
        if path[0] in seen_ends and len(chains) > 5:
            continue  # vary the starting points a little
        seen_ends.add(path[0])
        chains.append({"code": code, "depth": d, "path": path})
        if len(chains) >= 15:
            break

    return {
        "unlocks": {c: len(v) for c, v in unlocks.items() if c in records},
        "reach": {c: n for c, n in reach.items() if c in records},
        "depth": {c: d for c, d in depth.items() if d},
        "chains": chains,
        "missing": sorted(({"code": c, "needed_by": sorted(v)} for c, v in missing.items()),
                          key=lambda m: (-len(m["needed_by"]), m["code"])),
    }


# ---------------------------------------------------------------- topic overlap

WEEK_STOP = set("""week weeks review revision final finals midterm mid term exam exams examination quiz quizzes test tests
holiday break presentation presentations project projects lecture lectures tutorial tutorials class introduction overview
summary conclusion part chapter chapters ii iii iv vi vii viii course semester discussion discussions case cases reading
readings assignment assignments paper papers group groups wrap session sessions concepts concept basic advanced applications
application theory practice""".split())


def _week_tokens(text: str) -> list[str]:
    return [t for t in tokens(text) if t not in WEEK_STOP and not t.isdigit()]


def overlaps(records: dict[str, dict], min_score: float = 0.5, min_weeks: int = 5, limit: int = 300) -> list[dict]:
    """Undergraduate course pairs whose weekly plans cover much the same topics, with the matching weeks as evidence."""
    weeks: dict[str, list[tuple[str, list[str]]]] = {}
    for code, r in records.items():
        if r.get("career") != "Undergraduate":
            continue
        plan = [(w.get("topic") or "").strip() for w in (r.get("outline") or {}).get("teaching_plan") or []]
        plan = [(t, _week_tokens(t)) for t in plan if t]
        plan = [(t, toks) for t, toks in plan if toks]
        if len(plan) >= min_weeks:
            weeks[code] = plan
    if len(weeks) < 2:
        return []

    docs = {c: Counter(t for _, toks in plan for t in toks) for c, plan in weeks.items()}
    n = len(docs)
    df = Counter(t for d in docs.values() for t in d)
    idf = {t: math.log(n / d) for t, d in df.items()}
    vec = {}
    for c, d in docs.items():
        v = {t: (1 + math.log(f)) * idf[t] for t, f in d.items() if idf[t] > 0}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1
        vec[c] = {t: x / norm for t, x in v.items()}

    postings: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for c, v in vec.items():
        for t, x in v.items():
            if df[t] <= max(3, n // 20):  # common words score but do not propose pairs
                postings[t].append((c, x))
    cand: Counter = Counter()
    for plist in postings.values():
        for i, (a, xa) in enumerate(plist):
            for b, xb in plist[i + 1:]:
                cand[(a, b) if a < b else (b, a)] += xa * xb

    def cos(a: str, b: str) -> float:
        va, vb = vec[a], vec[b]
        if len(va) > len(vb):
            va, vb = vb, va
        return sum(x * vb.get(t, 0.0) for t, x in va.items())

    def stem(title: str) -> str:  # "Orchestral Training IV" -> "orchestral training"
        t = re.sub(r"\([^)]*\)", " ", (title or "").lower())
        t = re.sub(r"\b(i{1,3}|iv|v|vi{0,3}|ix|x|\d+|part|level|honours|honors|advanced|elementary|intermediate)\b", " ", t)
        return " ".join(t.split())

    def variant(a: str, b: str) -> bool:  # CSC3001 vs CSC3001H, ENG1001M vs ENG1001T
        return re.sub(r"[A-Z]$", "", a) == re.sub(r"[A-Z]$", "", b)

    out = []
    for (a, b), partial in cand.most_common(6000):
        if partial < min_score * 0.5 or variant(a, b):
            continue
        score = cos(a, b)
        if score < min_score:
            continue
        shared = []
        for ta, xa in weeks[a]:
            sa = set(xa)
            best, bt = 0.0, ""
            for tb, xb in weeks[b]:
                sb = set(xb)
                j = len(sa & sb) / len(sa | sb)
                if j > best:
                    best, bt = j, tb
            if best >= 0.5:
                shared.append([ta, bt])
        ra, rb = records[a], records[b]
        relation = ("exclusion" if b in (ra.get("exclusion") or []) or a in (rb.get("exclusion") or [])
                    else "prerequisite" if any(b in g for g in ra.get("prereq") or []) or any(a in g for g in rb.get("prereq") or [])
                    else "none")
        out.append({"a": a, "b": b, "score": round(score, 3), "relation": relation,
                    "share": round(min(1.0, len(shared) / min(len(weeks[a]), len(weeks[b]))), 2),
                    "identical": score >= 0.99,
                    "shared": shared[:8], "series": stem(ra.get("title")) == stem(rb.get("title")) or a[:3] == b[:3] == "PED"})
    out.sort(key=lambda p: -p["score"])
    return out[:limit]


# ---------------------------------------------------------------- everything, for /api/insights


def build(records: dict[str, dict]) -> dict:
    facts = {}
    for code, r in records.items():
        if r.get("career") == "Undergraduate":
            w = workload(r)
            if w:
                facts[code] = w
    graph = prereq_graph(records)
    for code in records:
        f = facts.setdefault(code, {})
        for key in ("unlocks", "reach", "depth"):
            if graph[key].get(code):
                f[key] = graph[key][code]
    facts = {c: f for c, f in facts.items() if f}
    gateways = sorted(((graph["reach"].get(c, 0), graph["unlocks"].get(c, 0), c) for c in records
                       if records[c].get("career") == "Undergraduate" and graph["unlocks"].get(c)), reverse=True)[:40]
    return {
        "courses": facts,
        "schools": school_summary(records, facts),
        "gateways": [{"code": c, "unlocks": u, "reach": r} for r, u, c in gateways],
        "chains": graph["chains"],
        "missing": graph["missing"],
        "overlaps": overlaps(records),
        "mix_keys": MIX_KEYS,
    }
