from cuhksz_courses.ingest_bb import offerings, parse_term, term_label


def test_parse_term():
    assert parse_term("2610UG") == (2026, 1)
    assert parse_term("2220UG") == (2022, 2)
    assert parse_term("2450UG") == (2024, 3)
    assert parse_term("2530UG") is None
    assert parse_term("2610PG") is None
    assert parse_term(None) is None


def test_term_label():
    assert term_label(2026, 1) == "2026-27 T1"
    assert term_label(2025, 3) == "2025-26 Summer"


def test_offerings_summary():
    entries = [
        {"courseId": "DDA422022204005", "name": "DDA4220:Deep Learning and Applications", "term": "2220UG"},
        {"courseId": "DDA422024204364", "name": "DDA4220:Deep Learning and Applications_L01", "term": "2420UG"},
        {"courseId": "DDA422025104181", "name": "DDA4220:Deep Learning and Applications_L01", "term": "2510UG"},
        {"courseId": "DDA422026103690", "name": "DDA4220:Deep Learning and Applications_L01", "term": "2610UG"},
        {"courseId": "DDA4220_MDS5122_AIR5011_AIR6011_MBI60112420", "name": "x", "term": "2420UG"},
        {"courseId": "X", "name": "postgrad", "term": "2610PG"},
    ]
    o = offerings(entries)
    assert [r["label"] for r in o["runs"]] == ["2022-23 T2", "2024-25 T2", "2025-26 T1", "2026-27 T1"]
    assert o["runs"][1]["shells"] == 2
    assert o["usual_terms"] == [1, 2]
    assert o["latest"] == "2026-27 T1"
    assert o["cross_listed"] == ["AIR5011", "AIR6011", "MBI6011", "MDS5122"]


def test_offerings_empty():
    assert offerings([])["latest"] is None
