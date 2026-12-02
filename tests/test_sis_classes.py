"""Class Search parsing, on pages from the mock (tests/mock_class_search.py)."""
import importlib.util
import json
from pathlib import Path

import pytest

from cuhksz_courses.sis_classes import (
    catalog_numbers,
    check_results,
    collapsed_groups,
    form_options,
    form_subjects,
    meetings,
    page_kind,
    parse_results,
    parse_term,
    pick_terms,
    redact_classes,
    results_term,
)

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("mock_cs", Path(__file__).with_name("mock_class_search.py"))
mock = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mock)


def test_page_kinds_and_form_options():
    form = mock.form().decode()
    assert page_kind(form) == "form"
    assert [o["label"] for o in form_options(form, "CLASS_SRCH_WRK2_STRM")] == ["2026-27 Term 1", "2026-27 Term 2"]
    assert [o["value"] for o in form_options(form, "SSR_CLSRCH_WRK_SUBJECT")] == ["AIE", "BIG", "EMPTY"]
    assert page_kind(mock.results("AIE").decode()) == "results"
    assert page_kind("<html>login</html>") == "other"


def test_results_rows_carry_their_course():
    mock.State.expanded = {0}
    rows = parse_results(mock.results("AIE").decode())
    assert [(r["code"], r["class_nbr"], r["section"], r["component"], r["status"]) for r in rows] == [
        ("AIE1001", "1101", "L01-LEC", "LEC", "Open"), ("AIE1001", "1102", "T01-TUT", "TUT", "Closed"),
        ("AIE1001", "1103", "L02-LEC", "LEC", "Open"), ("AIE1001", "1104", "T02-TUT", "TUT", "Open"),
        ("AIE2001", "1201", "L01-LEC", "LEC", "Wait List")]
    assert rows[0]["title"].startswith("Introduction to AI Programming")
    assert rows[0]["instructor"] == "Ada Lovelace" and rows[0]["room"] == "TB 101"
    assert rows[0]["dates"] == "2027.01.11 - 2027.05.08"
    assert (rows[0]["enrolled"], rows[0]["capacity"], rows[0]["session"]) == (95, 110, "Regular")
    two = rows[3]["slots"]  # one section, two meetings in different rooms
    assert [(s["days_times"], s["room"]) for s in two] == [("Mo 18:00 - 18:50", "TB 104"), ("We 18:00 - 18:50", "TB 105")]


def test_stock_campus_solutions_layout_still_parses():
    html = ('<div id="DERIVED_CLSRCH_DESCR200$0">CSC&nbsp; 3001 - Algorithms</div>'
            '<a id="MTG_CLASS_NBR$0">2201</a><span id="MTG_CLASSNAME$0">L01-LEC<br>Regular</span>'
            '<span id="MTG_DAYTIME$0">MoWe 10:30AM - 11:50AM</span>')
    [r] = parse_results(html)
    assert (r["code"], r["class_nbr"], r["section"], r["days_times"]) == ("CSC3001", "2201", "L01-LEC", "MoWe 10:30AM - 11:50AM")


def test_collapsed_courses_and_wrong_results_are_noticed():
    mock.State.expanded = set()
    mock.State.term = "2610"
    html = mock.results("AIE").decode()
    assert collapsed_groups(html) == ["$ICField106$hviewall$0"]  # AIE1001 shows 3 of 4 sections
    mock.State.expanded = {0}
    assert collapsed_groups(mock.results("AIE").decode()) == []  # pressed: the link now says "View 3"
    mock.State.expanded = set()
    assert results_term(html) == "2026-27 Term 1"
    assert check_results(html, "2026-27 Term 1", "AIE") == ""
    assert "not 2026-27 Term 2" in check_results(html, "2026-27 Term 2", "AIE")
    assert "not GGE" in check_results(html, "2026-27 Term 1", "GGE")
    assert "Test STUDENT" not in redact_classes(html)


def test_times_stay_with_their_section_when_ids_skip():
    """Shown sections are numbered with gaps (hidden ones count), meetings run on: pair them by meeting row."""
    mock.State.expanded = set()  # AIE1001 shows 3 of 4 sections, so AIE2001's section id jumps
    rows = parse_results(mock.results("AIE").decode())
    assert [(r["class_nbr"], r["days_times"]) for r in rows] == [
        ("1101", "MoWe 10:30 - 11:50"), ("1102", "Fr 13:30 - 14:20"), ("1103", "TuTh 08:30 - 09:50"),
        ("1201", "TuTh 15:30 - 16:50")]
    mock.State.expanded = {0}
    two = parse_results(mock.results("AIE").decode())[3]  # T02-TUT meets twice: two meeting rows
    assert two["days_times"] == "Mo 18:00 - 18:50 / We 18:00 - 18:50"
    assert meetings(two["days_times"]) == [{"day": 0, "start": 1080, "end": 1130}, {"day": 2, "start": 1080, "end": 1130}]


def test_meeting_times():
    assert meetings("MoWe 10:30AM - 11:50AM") == [{"day": 0, "start": 630, "end": 710}, {"day": 2, "start": 630, "end": 710}]
    assert meetings("Fr 12:00PM - 1:20PM") == [{"day": 4, "start": 720, "end": 800}]
    assert meetings("TuTh 08:30 - 09:50") == [{"day": 1, "start": 510, "end": 590}, {"day": 3, "start": 510, "end": 590}]
    assert meetings("TBA") == []


def test_parse_term_dedupes_split_pages_and_skips_other_terms(tmp_path):
    mock.State.term, mock.State.expanded = "2620", {0}
    (tmp_path / "AIE.html").write_bytes(mock.results("AIE"))
    (tmp_path / "AIE-1001.html").write_bytes(mock.results("AIE", op="E", value="1001"))  # overlaps AIE.html
    mock.State.term = "2610"
    (tmp_path / "BIG.html").write_bytes(mock.results("BIG", career="TPG"))  # a Term 1 page in the Term 2 folder
    (tmp_path / "term.json").write_text(json.dumps({"value": "2620", "label": "2026-27 Term 2"}))
    courses = parse_term(tmp_path)
    assert sorted(courses) == ["AIE1001", "AIE2001"]
    assert len(courses["AIE1001"]["sections"]) == 4
    assert courses["AIE2001"]["sections"][0]["meetings"][0] == {"day": 1, "start": 930, "end": 1010, "room": "TD 201"}
    rooms = [m["room"] for m in courses["AIE1001"]["sections"][3]["meetings"]]
    assert rooms == ["TB 104", "TB 105"]


def test_catalog_numbers_for_splitting_a_big_subject():
    codes = ["AIE1001", "AIE2001", "AIEX", "AIR1001", "CSC1001", "AIE3001H"]
    assert catalog_numbers("AIE", codes) == ["1001", "2001", "3001H"]


@pytest.mark.skipif(not (ROOT / "raw/sis/classes/_record/bad-2026-11-29/GGE.html").exists(), reason="no real SIS page here")
def test_the_real_page_saved_on_2026_11_29():
    """That run saved AIE Term 1 results under GGE / Term 2: the check must refuse it, the parser must read it."""
    html = (ROOT / "raw/sis/classes/_record/bad-2026-11-29/GGE.html").read_text(encoding="utf-8")
    assert check_results(html, "2026-27 Term 2", "GGE")
    rows = parse_results(html)
    assert rows and all(r["code"].startswith("AIE") and r["class_nbr"].isdigit() for r in rows)
    assert rows[0]["days_times"] == "TuTh 10:30 - 11:50" and rows[0]["capacity"] == 110
    # Section ids there skip numbers (0-3, 6-18, 21-27, 30...) but meeting cells count 0..27, so times
    # must come from each section's own meeting rows. These were wrong before 2026-12-02:
    times = {r["class_nbr"]: r["days_times"] for r in rows}
    assert times["4243"] == "Mo 13:30 - 15:20"  # AIE1901 S02 (section $6, meeting $4)
    assert times["4401"] == "Th 19:30 - 20:50"  # AIE3005 T02
    assert times["4861"] == "Fr 13:30 - 16:20"  # section $30, meeting $24
    assert times["2731"] == "TBA"
    assert all(times.values()) and len(set(times)) == len(rows) == 28


def test_subject_field_dropdown_or_text_box():
    mock.State.form = {}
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
