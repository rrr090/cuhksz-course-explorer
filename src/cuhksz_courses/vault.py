"""Generate an Obsidian vault from app/data.json (the same data the web app uses).

vault/
  00 Start here.md
  Streams/<Stream>.md
  Courses/<CODE> <Title>.md      frontmatter + everything known + "## My notes"

Everything from "## My notes" down is kept when the vault is rebuilt, so
notes written in Obsidian survive.
"""
from __future__ import annotations

import json
import pathlib
import re

TAIL_MARKER = "## My notes"
DEFAULT_TAIL = f"{TAIL_MARKER}\n\n- \n"
STREAM_KEYS = ("theory", "embodied", "science", "business")


def _yaml(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def stem(course: dict) -> str:
    title = re.sub(r'[\\/:*?"<>|#^\[\]]', " ", course["title"])
    return f"{course['code']} {' '.join(title.split())}"


def _link(courses: dict, code: str) -> str:
    return f"[[{stem(courses[code])}]]" if code in courses else code


def _tail(path: pathlib.Path) -> str:
    if path.exists():
        text = path.read_text(encoding="utf-8")
        i = text.find(TAIL_MARKER)
        if i >= 0:
            return text[i:]
    return DEFAULT_TAIL


def course_note(c: dict, courses: dict, prereqs: dict, similar: list[tuple[str, float]], tail: str) -> str:
    p = c.get("profile") or {}
    o = c.get("offerings") or {}
    tags = ["course", c["subject"].lower(), *[f"stream/{s}" for s in c["streams"]], *[f"topic/{t.replace(' ', '-')}" for t in p.get("topics", [])]]
    front = [
        "---",
        f"code: {c['code']}",
        f"title: {_yaml(c['title'])}",
        f"title_zh: {_yaml(c.get('title_zh') or '')}",
        f"units: {c['units']}",
        f"level: {c['level']}",
        f"usually_offered: {_yaml(['Summer' if t == 3 else f'T{t}' for t in o.get('usual_terms', [])])}",
        f"last_run: {_yaml(o.get('latest'))}",
        f"counts_toward: {_yaml([r['label'] for r in c['roles']])}",
        f"tags: {_yaml(tags)}",
        "---",
        "",
        f"# {c['code']} {c['title']}",
        "",
    ]
    body: list[str] = []
    if c.get("title_zh"):
        body += [f"*{c['title_zh']}* · {c['units']} units · {c['level']}-level", ""]
    desc = p.get("summary") or (c.get("guide") or {}).get("description")
    body += ["## Description", "", desc or "_No description collected yet._", ""]
    if c.get("guide"):
        body += [f"Source: [library course guide]({c['guide']['url']})", ""]
    if p.get("topics"):
        body += ["## Topics", "", ", ".join(p["topics"]), ""]
    groups = prereqs.get(c["code"], [])  # official SIS groups only
    rec = [x["code"] for x in p.get("prereqs") or [] if x.get("kind") == "recommended"]
    if groups or rec:
        body += ["## Prerequisites", ""]
        body += [f"- {' or '.join(_link(courses, a) for a in g)}" for g in groups]
        body += [f"- Helpful background: {', '.join(_link(courses, a) for a in rec)}"] if rec else []
        body += [""]
    if p.get("intensity"):
        i = p["intensity"]
        body += [f"Intensity (1-5): maths {i['math']}, coding {i['coding']}, theory {i['theory']} · confidence: {p.get('confidence', '?')}", ""]
    if p.get("assessment"):
        body += ["## Assessment", ""] + [f"- {a['item']}: {a['weight']}%" for a in p["assessment"]] + [""]
    unlocks = sorted(k for k, groups in prereqs.items() if any(c["code"] in alts for alts in groups))
    if unlocks:
        body += ["## Opens the way to", "", ", ".join(_link(courses, k) for k in unlocks), ""]
    if o.get("runs"):
        body += ["## When it runs", "", "Ran in: " + ", ".join(r["label"] for r in o["runs"]), ""]
    elif o:
        body += ["## When it runs", "", "Not run on Blackboard yet.", ""]
    prep = p.get("prep") or {}
    if prep.get("before") or prep.get("resources"):
        body += ["## How to prepare", ""] + [f"- {x}" for x in prep.get("before", [])]
        body += [f"- [{r['title']}]({r['url']})" if r.get("url") else f"- {r['title']}" for r in prep.get("resources", [])] + [""]
    books = [b if isinstance(b, str) else b["title"] for b in p.get("textbooks", [])] + [b["title"] for b in (c.get("guide") or {}).get("books", [])]
    if books:
        body += ["## Books", ""] + [f"- {b}" for b in dict.fromkeys(books)] + [""]
    if similar:
        body += ["## Similar courses", "", ", ".join(f"{_link(courses, k)} ({round(w * 100)}%)" for k, w in similar[:6]), ""]
    if c.get("materials"):
        body += ["## My materials", ""] + [f"- `{m['source']}`" for m in c["materials"]] + [""]
    return "\n".join(front + body) + "\n" + tail


def build_vault(data: dict, vault: pathlib.Path) -> int:
    courses = {k: v for k, v in data["courses"].items() if not v.get("slot") and not v.get("core")}
    prereqs = data.get("prereqs", {})
    sim: dict[str, list[tuple[str, float]]] = {}
    for e in data.get("edges", []):
        if e.get("type") == "similar":
            sim.setdefault(e["from"], []).append((e["to"], e.get("weight", 0)))
            sim.setdefault(e["to"], []).append((e["from"], e.get("weight", 0)))
    (vault / "Courses").mkdir(parents=True, exist_ok=True)
    (vault / "Streams").mkdir(parents=True, exist_ok=True)
    for code, c in courses.items():
        path = vault / "Courses" / f"{stem(c)}.md"
        path.write_text(course_note(c, courses, prereqs, sorted(sim.get(code, []), key=lambda x: -x[1]), _tail(path)), encoding="utf-8")

    scheme = data["scheme"]

    def bullet(item):
        alts = item if isinstance(item, list) else [item]
        return "- " + " **or** ".join(_link(courses, a) for a in alts)

    for key in STREAM_KEYS:
        s = scheme["streams"][key]
        lines = [f"# {s['label']}", "", f"Required ({s['required_units']} units):", ""] + [bullet(i) for i in s["required"]]
        lines += ["", f"Electives ({s['electives_units']} units; # courses count for at most {scheme['hash_cap_units']} units):", ""] + [bullet(i) for i in s["electives"]]
        (vault / "Streams" / f"{s['label']}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    start = [
        f"# {scheme['programme']}: course vault", "",
        f"Generated {data['generated']} from the course explorer. Edit only below `{TAIL_MARKER}` in course notes; the rest is rebuilt.", "",
        f"## School Package ({scheme['school_package']['units']} units)", "", *[bullet(i) for i in scheme["school_package"]["all"]], "",
        f"## Major Required ({scheme['major_required']['units']} units)", "", *[bullet(i) for i in scheme["major_required"]["all"]], "",
        f"## No stream: core AIE electives (at least {scheme['no_stream']['core_elective_min_units']} units)", "", *[bullet(i) for i in scheme["no_stream"]["core_electives"]], "",
        "## Streams", "", *[f"- [[{scheme['streams'][k]['label']}]]" for k in STREAM_KEYS], "",
    ]
    (vault / "00 Start here.md").write_text("\n".join(start) + "\n", encoding="utf-8")
    return len(courses)
