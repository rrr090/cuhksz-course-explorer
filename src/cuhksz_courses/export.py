"""Merge every source into app/data.json, the only file the web app reads.

Sources (each optional except the scheme):
  data/scheme.json            rules, course list, recommended patterns
  data/bb/offerings.json      which terms each course has run in (Blackboard)
  data/libguides.json         official description + recommended books (library)
  data/profiles/<CODE>.json   reviewed profiles: topics, prerequisites, intensity, prep guide
  data/text/<CODE>.jsonl      extracted material text (only the list of sources is exported)
  data/edges.json             computed correlations (similarity etc.)
  data/sis/<date>/catalog.json  official SIS catalogue (newest snapshot): description,
                              enrollment requirement, outline. Prerequisites come only from
                              SIS: a course SIS does not list has none (the profiles' inferred
                              ones are dropped from the export, the profile files are kept).
"""
from __future__ import annotations

import datetime as dt
import json
import pathlib

STREAM_KEYS = ("theory", "embodied", "science", "business")


def _load(path: pathlib.Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def _flat(items):
    for i in items:
        yield from (i if isinstance(i, list) else [i])


def roles(scheme: dict) -> dict[str, list[dict]]:
    """Every requirement slot a course can fill: [{'group': ..., 'stream': ..., 'label': ...}]."""
    out: dict[str, list[dict]] = {c: [] for c in scheme["courses"]}

    def add(code, group, label, stream=None):
        out.setdefault(code, []).append({"group": group, "stream": stream, "label": label})

    for item in scheme["school_package"]["all"]:
        alts = item if isinstance(item, list) else [item]
        for c in alts:
            add(c, "school_package", "School Package" + (f" (one of {' / '.join(alts)})" if len(alts) > 1 else ""))
    for c in scheme["major_required"]["all"]:
        add(c, "major_required", "Major Required")
    for c in scheme["no_stream"]["core_electives"]:
        add(c, "core_elective", "Core AIE elective (no stream: ≥12 units)")
    for key in STREAM_KEYS:
        s = scheme["streams"][key]
        for c in _flat(s["required"]):
            add(c, "stream_required", f"{s['label']}: required", key)
        for c in s["electives"]:
            add(c, "stream_elective", f"{s['label']}: elective", key)
    for block in scheme["university_core"]:
        for c in _flat(block["all"]):
            add(c, "university_core", block["label"])
    return out


def material_index(root: pathlib.Path, code: str) -> list[dict]:
    path = root / "data" / "text" / f"{code}.jsonl"
    if not path.exists():
        return []
    items = []
    for line in path.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        items.append({"source": r["source"], "kind": r["kind"], "pages": r.get("pages"), "chars": r.get("chars", 0)})
    return items


STOP = {"and", "of", "the", "to", "for", "in", "introduction", "home", "honours", "honors"}


def _words(text: str) -> set[str]:
    tokens = "".join(ch.lower() if ch.isalnum() else " " for ch in text).split()
    return {t.removesuffix("s") for t in tokens if len(t) > 2 and t not in STOP and not any(ch.isdigit() for ch in t)}


def guide_matches(scheme_title: str, guide_title: str) -> bool:
    """False when the library guide is about a differently named course (e.g. a renamed code)."""
    a, b = _words(scheme_title), _words(guide_title)
    return bool(a and b) and len(a & b) / len(a | b) >= 0.5


def sis_record(c: dict, req: dict) -> dict:
    """The part of a SIS catalogue row the app shows."""
    o = c.get("outline") or {}
    return {
        "title": c.get("title"),
        "units": c.get("units"),
        "career": c.get("career"),
        "grading": c.get("grading"),
        "components": [x["name"] for x in c.get("components", [])],
        "academic_org": c.get("academic_org"),
        "description": o.get("description_en") or c.get("description", ""),
        "description_zh": o.get("description_zh", ""),
        "requirement": req["text"],
        "prereq": req["prereq"],
        "coreq": req["coreq"],
        "exclusion": req["exclusion"],
        "notes": req["notes"],
        "check": req["check"],
        "outline": {k: o.get(k) for k in ("language", "prerequisites", "corequisites", "learning_outcomes",
                                          "assessment", "readings", "hours_per_week", "teaching_plan")} if o else None,
        "outline_error": c.get("outline_error"),
    }


def load_sis(root: pathlib.Path) -> tuple[dict, str | None]:
    from cuhksz_courses.sis_reqs import by_code, latest_dir, parse

    folder = latest_dir(root)
    catalog = _load(folder / "catalog.json", None)
    if not catalog:
        return {}, None
    out = {}
    for code, c in by_code(catalog).items():
        text = c.get("enrollment_requirement", "")
        out[code] = sis_record(c, {"text": text, **parse(text, code)})
    return out, folder.name


def build(root: pathlib.Path) -> dict:
    scheme = _load(root / "data" / "scheme.json", None)
    sis, sis_snapshot = load_sis(root)
    offerings = _load(root / "data" / "bb" / "offerings.json", {})
    guides = _load(root / "data" / "libguides.json", {})
    edges = _load(root / "data" / "edges.json", [])
    role_map = roles(scheme)
    hash_courses = set(scheme["hash_courses"])
    courses = {}
    for code, c in scheme["courses"].items():
        profile = _load(root / "data" / "profiles" / f"{code}.json", None)
        if profile and code not in sis:
            profile = {k: v for k, v in profile.items() if k not in ("prereqs", "prereq_groups")}
        guide = [dict(g, title_mismatch=not guide_matches(c["title"], g.get("listed_title", ""))) for g in (guides.get(code) or {}).get("guides") or []]
        level = int(code[3]) * 1000 if code[3:4].isdigit() else None
        courses[code] = {
            "code": code,
            "title": c["title"],
            "title_zh": c.get("title_zh"),
            "units": c["units"],
            "level": level,
            "subject": code[:3],
            "slot": bool(c.get("slot")),
            "core": c.get("core"),
            "hash": code in hash_courses,
            "roles": role_map.get(code, []),
            "streams": sorted({r["stream"] for r in role_map.get(code, []) if r["stream"]}),
            "offerings": offerings.get(code),
            "guide": guide[0] if guide else None,
            "profile": profile,
            "materials": material_index(root, code),
            "sis": sis.get(code),
        }
    drop_scheme_conflicts(scheme, courses)
    # The student's current enrolment (data/bb/enrolled.json, from Blackboard's own course list).
    enrolled = []
    for course in _load(root / "data" / "bb" / "enrolled.json", []):
        code, _, title = course.get("name", "").partition(":")
        if course.get("role", "Student") == "Student":
            enrolled.append({"code": code, "title": title.split("_L")[0].strip(), "term": course.get("courseId", "")[len(code):len(code) + 4]})
    return {
        "generated": dt.datetime.now().isoformat(timespec="seconds"),
        "enrolled": enrolled,
        "scheme": scheme,
        "courses": courses,
        "edges": edges,
        "sis_snapshot": sis_snapshot,
        # Official SIS rules only.
        "prereqs": {code: cr["sis"]["prereq"] for code, cr in courses.items() if cr["sis"] and cr["sis"]["prereq"]},
        "coreqs": {code: cr["sis"]["coreq"] for code, cr in courses.items() if cr["sis"] and cr["sis"]["coreq"]},
        "exclusions": {code: cr["sis"]["exclusion"] for code, cr in courses.items() if cr["sis"] and cr["sis"]["exclusion"]},
    }


def required_together(scheme: dict) -> set[str]:
    """Courses the scheme requires outright (no alternative): they can never exclude each other."""
    fixed = [c for c in scheme["school_package"]["all"] if isinstance(c, str)]
    return set(fixed) | set(scheme["major_required"]["all"])


def drop_scheme_conflicts(scheme: dict, courses: dict) -> None:
    """SIS sometimes lists a required sequence as mutual exclusions (AIE4901/AIE4902). The scheme wins."""
    req = required_together(scheme)
    for code, cr in courses.items():
        sis = cr["sis"]
        if not sis or code not in req:
            continue
        bad = [x for x in sis["exclusion"] if x in req]
        if bad:
            sis["exclusion"] = [x for x in sis["exclusion"] if x not in bad]
            sis["overridden"] = [f"SIS lists {x} as an exclusion, but the study scheme requires both; ignored" for x in bad]


def write(root: pathlib.Path) -> pathlib.Path:
    data = build(root)
    out = root / "app" / "data.json"
    out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return out
