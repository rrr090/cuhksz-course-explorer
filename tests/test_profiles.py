import json
import pathlib

from cuhksz_courses.correlate import similar_edges
from cuhksz_courses.profiles_seed import P, R, profile, seed

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_every_scheme_course_has_a_valid_profile():
    scheme = json.loads((ROOT / "data" / "scheme.json").read_text(encoding="utf-8"))
    codes = {c for c, v in scheme["courses"].items() if "core" not in v and not v.get("slot")}
    assert codes == set(P)
    for code in P:
        p = profile(code)  # raises on unknown topics
        assert p["topics"] and p["summary"]
        assert all(0 <= v <= 5 for v in p["intensity"].values())
        for group in p["prereq_groups"]:
            assert all(c in scheme["courses"] and c != code for c in group)
        assert all(r["url"].startswith("http") for r in p["prep"]["resources"])
    assert {k for e in P.values() for k in e[6]} <= set(R)


def test_seed_keeps_reviewed_profiles(tmp_path: pathlib.Path):
    (tmp_path / "data" / "profiles").mkdir(parents=True)
    mine = {"code": "MAT1001", "summary": "my own words", "reviewed": True}
    (tmp_path / "data" / "profiles" / "MAT1001.json").write_text(json.dumps(mine), encoding="utf-8")
    written, kept = seed(tmp_path)
    assert (written, kept) == (len(P) - 1, 1)
    assert json.loads((tmp_path / "data" / "profiles" / "MAT1001.json").read_text(encoding="utf-8"))["summary"] == "my own words"


def test_similar_edges_prefer_shared_topics():
    courses = {
        "A": {"title": "Linear Algebra", "topics": ["linear-algebra"], "text": "matrices eigenvalues"},
        "B": {"title": "Honours Linear Algebra", "topics": ["linear-algebra"], "text": "matrices eigenvalues proofs"},
        "C": {"title": "Accounting", "topics": ["accounting"], "text": "ledgers"},
    }
    edges = similar_edges(courses)
    assert [(e["from"], e["to"]) for e in edges] == [("A", "B")]
