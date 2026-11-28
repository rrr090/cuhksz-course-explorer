"""SIS parsers, checked on pages saved from sis.cuhk.edu.cn.

The pages live in raw/sis/catalog/ (git-ignored, university-internal), so the
tests skip when they are not on this machine.
"""
import json
from pathlib import Path

import pytest

from cuhksz_courses import sis

FIX = Path(__file__).resolve().parents[1] / "raw" / "sis" / "catalog"


def page(name: str) -> str:
    f = FIX / name
    if not f.exists():
        pytest.skip(f"{name} not saved on this machine")
    return f.read_text(encoding="utf-8")


def test_page_kind():
    assert sis.page_kind(page("browse-A_ACT-AIE-expanded.html")) == "browse"
    assert sis.page_kind(page("MAT2040-detail-sep.html")) == "detail"
    assert sis.page_kind(page("AIE1001-outline.html")) == "outline"


def test_parse_browse_rows_are_global():
    subs = sis.parse_browse(page("browse-A_ACT-AIE-expanded.html"))
    codes = [s["code"] for s in subs]
    assert codes == ["ACM", "ACT", "AIE", "AIR", "AIS", "AIT", "ART"]
    assert [s["idx"] for s in subs] == list(range(7))
    aie = subs[2]
    assert aie["name"] == "Artificial Intelligence"
    assert len(aie["courses"]) == 55
    assert aie["courses"][0] == {"row": 103, "nbr": "1001", "title": "Introduction to AI Programming"}
    assert len(subs[1]["courses"]) == 103  # ACT expanded too, rows 0..102
    assert subs[3]["courses"] == []  # AIR collapsed on this page


def test_parse_detail():
    d = sis.parse_detail(page("MAT2040-detail-sep.html"))
    assert (d["subject"], d["nbr"], d["title"]) == ("MAT", "2040", "Linear Algebra")
    assert d["units"] == 3.0
    assert d["career"] == "Undergraduate"
    assert d["components"] == [{"name": "Lecture", "status": "Required"}, {"name": "Tutorial", "status": "Required"}]
    assert d["enrollment_requirement"].startswith("Students who have taken MAT2041")
    assert "singular value decomposition" in d["description"]
    assert d["has_outline_button"]


def test_parse_outline():
    o = sis.parse_outline(page("AIE1001-outline.html"))
    assert (o["subject"], o["nbr"]) == ("AIE", "1001")
    assert o["language"] == "English"
    assert o["prerequisites"] == "" and o["corequisites"] == ""
    assert o["description_zh"].startswith("本课程")
    assert o["assessment"] == [
        {"component": "Assignments", "weight": 40.0},
        {"component": "Midterm Quiz", "weight": 20.0},
        {"component": "Final Exam", "weight": 40.0},
    ]
    assert [r["isbn"] for r in o["readings"]] == ["978-1449355739", "978-3319584867", "979-8874154950"]
    assert {r["type"] for r in o["readings"]} == {"Recommended Reading"}
    assert o["hours_per_week"] == [{"activity": "Lecture", "hours": 3.0}, {"activity": "Tutorial", "hours": 1.0}]
    assert [w["week"] for w in o["teaching_plan"]] == [str(i) for i in range(1, 15)]  # numeric order, not 1,10,11
    assert o["learning_outcomes"].count("Students will") == 6


def test_redact_drops_session_id():
    html = '<input type="hidden" name="ICSID" id="ICSID" value="abc123secret">'
    assert "abc123secret" not in sis.redact(html)


def test_parse_all(tmp_path):
    subj = tmp_path / "MAT"
    subj.mkdir()
    (subj / "MAT2040.detail.html").write_text(page("MAT2040-detail-sep.html"), encoding="utf-8")
    aie = tmp_path / "AIE"
    aie.mkdir()
    (aie / "AIE1001.detail.html").write_text(page("MAT2040-detail-sep.html"), encoding="utf-8")  # mismatch on purpose
    (aie / "AIE1001.outline.html").write_text(page("AIE1001-outline.html"), encoding="utf-8")
    (tmp_path / "index.jsonl").write_text(
        json.dumps({"key": "MAT2040", "status": "ok", "outline_error": "no outline button"}) + "\n", encoding="utf-8"
    )
    out = tmp_path / "catalog.json"
    summary = sis.parse_all(tmp_path, out)
    assert summary["courses"] == 2 and summary["with_outline"] == 1
    assert any("outline heading" in p for p in summary["problems"])
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["courses"]["MAT2040"]["outline_error"] == "no outline button"
    assert data["courses"]["AIE1001"]["outline"]["language"] == "English"
