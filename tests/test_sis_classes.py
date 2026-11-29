"""Class Search parsing, on pages from the mock (tests/mock_class_search.py)."""
import importlib.util
import json
from pathlib import Path

from cuhksz_courses.sis_classes import (
    form_options,
    form_subjects,
    meetings,
    page_kind,
    parse_results,
    parse_term,
    pick_terms,
)

spec = importlib.util.spec_from_file_location("mock_cs", Path(__file__).with_name("mock_class_search.py"))
mock = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mock)


def test_page_kinds_and_form_options():
    form = mock.form().decode()
    assert page_kind(form) == "form"
    assert [o["label"] for o in form_options(form, "CLASS_SRCH_WRK2_STRM")] == ["2026-27 Term 1", "2026-27 Term 2"]
    assert [o["value"] for o in form_options(form, "SSR_CLSRCH_WRK_SUBJECT_SRCH")] == ["AIE", "BIG", "EMPTY"]
    assert page_kind(mock.results("AIE", "", False).decode()) == "results"
    assert page_kind("<html>login</html>") == "other"


def test_results_rows_carry_their_course():
    rows = parse_results(mock.results("AIE", "", False).decode())
    assert [(r["code"], r["class_nbr"], r["component"], r["status"]) for r in rows] == [
        ("AIE1001", "1101", "LEC", "Open"), ("AIE1001", "1102", "TUT", "Closed"), ("AIE2001", "1201", "LEC", "Wait List")]
    assert rows[0]["title"].startswith("Introduction to AI Programming")
    assert rows[0]["instructor"] == "Ada Lovelace" and rows[0]["room"] == "TB 101"
    assert rows[0]["dates"] == "2027/01/11 - 2027/05/08"


def test_meeting_times():
    assert meetings("MoWe 10:30AM - 11:50AM") == [{"day": 0, "start": 630, "end": 710}, {"day": 2, "start": 630, "end": 710}]
    assert meetings("Fr 12:00PM - 1:20PM") == [{"day": 4, "start": 720, "end": 800}]
    assert meetings("TuTh 08:30 - 09:50") == [{"day": 1, "start": 510, "end": 590}, {"day": 3, "start": 510, "end": 590}]
    assert meetings("TBA") == []


def test_parse_term_dedupes_split_pages(tmp_path):
    (tmp_path / "AIE.html").write_bytes(mock.results("AIE", "", False))
    (tmp_path / "AIE-1.html").write_bytes(mock.results("AIE", "1", False))  # overlaps AIE.html
    (tmp_path / "term.json").write_text(json.dumps({"value": "2620", "label": "2026-27 Term 2"}))
    courses = parse_term(tmp_path)
    assert sorted(courses) == ["AIE1001", "AIE2001"]
    assert len(courses["AIE1001"]["sections"]) == 2
    assert courses["AIE2001"]["sections"][0]["meetings"][0] == {"day": 1, "start": 930, "end": 1010}


def test_subject_field_dropdown_or_text_box():
    assert form_subjects(mock.form().decode(), ["CSC"]) == ("select", [{"value": v, "label": v, "selected": False} for v in mock.SUBJECTS])
    mock.SUBJECT_TEXT = True
    try:
        mode, subs = form_subjects(mock.form().decode(), ["AIE", "CSC"])
    finally:
        mock.SUBJECT_TEXT = False
    assert mode == "text" and [x["value"] for x in subs] == ["AIE", "CSC"]
    assert form_subjects("<form><input id='OTHER'></form>", ["AIE"]) == ("none", [])


def test_pick_terms_needs_one_clear_term():
    opts = [{"value": v, "label": l} for v, l in [("2520", "2025-26 Term 2"), ("2610", "2026-27 Term 1"), ("2620", "2026-27 Term 2")]]
    assert pick_terms(opts, ["2026-27 Term 2"]) == ([opts[2]], "")
    assert pick_terms(opts, ["2610"]) == ([opts[1]], "")
    assert pick_terms(opts, ["2026-27 term 1", "2620"])[0] == [opts[1], opts[2]]
    chosen, problem = pick_terms(opts, ["Term 2"])
    assert not chosen and "matches 2 terms" in problem
    assert pick_terms(opts, ["Summer"])[1] == '"Summer" matches no term'
    assert pick_terms(opts, None)[0] == []
