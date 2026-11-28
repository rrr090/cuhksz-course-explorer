import os
import pathlib

import pytest

from cuhksz_courses.scheme import check_against_pdf, load_scheme, parse_course_rows

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCHEME = load_scheme(ROOT / "data" / "scheme.json")
PDF = pathlib.Path(os.environ.get("SCHEME_PDF", pathlib.Path.home() / "Desktop" / "studypdf" / "AI Study Scheme.pdf"))


def test_parse_course_rows_skips_headers_and_keeps_first():
    rows = [
        ["Course Code", "Course Title (English)", "Course Title (Chinese)", "Unit(s)"],
        ["CSC4012", "Introduction to Quantum\nComputation", "量子計算", "3"],
        ["AIE2081", "Independent Study I", "獨立學習（一）", "2"],
        ["AIE2081", "Independent Study I", "獨立學習（一）", "2"],
        [None, None, None, None],
    ]
    assert parse_course_rows(rows) == {"CSC4012": 3, "AIE2081": 2}


@pytest.mark.skipif(not PDF.exists(), reason="scheme PDF not available")
def test_scheme_json_matches_pdf_course_list():
    assert check_against_pdf(SCHEME, PDF) == []
