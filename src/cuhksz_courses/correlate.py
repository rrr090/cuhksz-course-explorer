"""Compute data/edges.json: "similar" links between courses.

Score = 0.6 * Jaccard(topic tags) + 0.4 * TF-IDF cosine(title + summary + library
description). Each course keeps its top neighbours above a threshold.
Prerequisite links are not edges here; the app draws them from the profiles.
"""
from __future__ import annotations

import json
import math
import pathlib
import re
from collections import Counter

STOP = set("""a an and are as at be by course courses covers covering for from in include includes including into is it its
of on or students such that the their this to topics with will well also basic introduction introduces fundamental
fundamentals principles concepts methods applications using based learn study""".split())


def _tokens(text: str) -> list[str]:
    return [w.removesuffix("s") for w in re.findall(r"[a-z][a-z\-]+", text.lower()) if w not in STOP and len(w) > 2]


def _tfidf(docs: dict[str, list[str]]) -> dict[str, dict[str, float]]:
    df = Counter(w for toks in docs.values() for w in set(toks))
    n = len(docs)
    vecs = {}
    for k, toks in docs.items():
        tf = Counter(toks)
        v = {w: (c / len(toks)) * math.log((1 + n) / (1 + df[w])) for w, c in tf.items()} if toks else {}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        vecs[k] = {w: x / norm for w, x in v.items()}
    return vecs


def similar_edges(courses: dict[str, dict], top: int = 4, threshold: float = 0.22) -> list[dict]:
    """courses: code -> {"title", "topics", "text"}."""
    vecs = _tfidf({k: _tokens(f"{c['title']} {c['title']} {c.get('text', '')}") for k, c in courses.items()})
    codes = sorted(courses)
    best: dict[str, list[tuple[float, str]]] = {k: [] for k in codes}
    for i, a in enumerate(codes):
        for b in codes[i + 1:]:
            ta, tb = set(courses[a]["topics"]), set(courses[b]["topics"])
            jac = len(ta & tb) / len(ta | tb) if ta | tb else 0.0
            cos = sum(x * vecs[b].get(w, 0.0) for w, x in vecs[a].items())
            score = 0.6 * jac + 0.4 * cos
            if score >= threshold:
                best[a].append((score, b))
                best[b].append((score, a))
    pairs: dict[tuple[str, str], float] = {}
    for a, lst in best.items():
        for score, b in sorted(lst, reverse=True)[:top]:
            pairs[tuple(sorted((a, b)))] = round(score, 3)
    return [{"from": a, "to": b, "type": "similar", "weight": w} for (a, b), w in sorted(pairs.items())]


def compute(root: pathlib.Path) -> list[dict]:
    scheme = json.loads((root / "data" / "scheme.json").read_text(encoding="utf-8"))
    guides_path = root / "data" / "libguides.json"
    guides = json.loads(guides_path.read_text(encoding="utf-8")) if guides_path.exists() else {}
    text_path = root / "data" / "cache" / "libguides_text.json"  # library wording, kept out of git
    guide_text = json.loads(text_path.read_text(encoding="utf-8")) if text_path.exists() else {}
    courses = {}
    for code, c in scheme["courses"].items():
        path = root / "data" / "profiles" / f"{code}.json"
        if c.get("slot") or c.get("core") or not path.exists():
            continue
        p = json.loads(path.read_text(encoding="utf-8"))
        g = ((guides.get(code) or {}).get("guides") or [{}])[0]
        extra = g.get("description") or " ".join(guide_text.get(code, []))
        courses[code] = {"title": c["title"], "topics": p.get("topics", []), "text": f"{p.get('summary', '')} {extra}"}
    edges = similar_edges(courses)
    (root / "data" / "edges.json").write_text(json.dumps(edges, indent=1) + "\n", encoding="utf-8")
    return edges
