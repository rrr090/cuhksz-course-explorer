"""Requirement parser, on strings copied from real SIS detail pages."""
import pytest

from cuhksz_courses.sis_reqs import parse


def P(text, code=""):
    return parse(text, code)["prereq"]


def test_semicolon_and_brackets():
    assert P("Prerequisite: (MAT1001 or MAT1011 or MAT1002); (MAT2040 or MAT2041 or MAT2042)") == [
        ["MAT1001", "MAT1011", "MAT1002"], ["MAT2040", "MAT2041", "MAT2042"]]


def test_nested_or_of_and_becomes_cnf():
    text = "{(AIE1001) or [(CSC1001 or CSC1003 or CSC1005); (CSC1002 or CSC1004 or CSC1006)]} ; (CSC3100 or CSC3200)"
    assert P(text) == [
        ["AIE1001", "CSC1001", "CSC1003", "CSC1005"],
        ["AIE1001", "CSC1002", "CSC1004", "CSC1006"],
        ["CSC3100", "CSC3200"],
    ]


def test_numbered_clauses_with_exclusion():
    r = parse("1. Prerequisite: MAT1011\n2. Exclusion: MAT1002", "MAT1012")
    assert r["prereq"] == [["MAT1011"]] and r["exclusion"] == ["MAT1002"] and not r["check"]


def test_students_must_take_first_and_cannot_take():
    r = parse("Students must take MAT1001 or MAT1010 or MAT1011 first.\nStudents who have taken MAT1012 cannot take this course.", "MAT1002")
    assert r["prereq"] == [["MAT1001", "MAT1010", "MAT1011"]] and r["exclusion"] == ["MAT1012"]


def test_exclusion_list_separators_all_mean_any():
    r = parse("Students who have taken MAT2040, MAT2041 and MAT2041A cannot take this course.", "MAT2042")
    assert r["exclusion"] == ["MAT2040", "MAT2041", "MAT2041A"] and r["prereq"] == []


@pytest.mark.parametrize("text, want", [
    ("Pre: STA2001 or STA2003/2001H", [["STA2001", "STA2003", "STA2001H"]]),
    ("Students must take STA2001&2002 first.", [["STA2001"], ["STA2002"]]),
    ("Students must take ENG1002/1002T/(ENL1001 and 1003) first.",
     [["ENG1002", "ENG1002T", "ENL1001"], ["ENG1002", "ENG1002T", "ENL1003"]]),
    ("Prerequisite: MAT2040 or MAT 2041", [["MAT2040", "MAT2041"]]),
    ("Students must take (CSC1001 or CSC1003) &CSC3002 first.", [["CSC1001", "CSC1003"], ["CSC3002"]]),
    ("Students must take STA3010;MAT2040;MAT1001or MAT1003 or ,MAT1011 first.",
     [["STA3010"], ["MAT2040"], ["MAT1001", "MAT1003", "MAT1011"]]),
    ("Students must takeMUS4023 first.", [["MUS4023"]]),
    ("Pre: ENG2002B/S/H", [["ENG2002B", "ENG2002S", "ENG2002H"]]),
    ("Prerequisite:(CSC1001 or AIE1001)；(MAT1002 or MAT1012)", [["CSC1001", "AIE1001"], ["MAT1002", "MAT1012"]]),
])
def test_shorthand(text, want):
    assert P(text) == want


def test_or_does_not_become_a_code():
    assert P("ENL1001 or 1003") == [["ENL1001", "ENL1003"]]


def test_corequisite_and_together_with():
    r = parse("Prerequisite: CSC3001\nCorequisite: CSC3100 or CSC3200\nExclusion: CSC4120H", "CSC4120")
    assert r["prereq"] == [["CSC3001"]] and r["coreq"] == [["CSC3100", "CSC3200"]] and r["exclusion"] == ["CSC4120H"]
    assert parse("Students must take this course together with ECE2001 or EIE2001.")["coreq"] == [["ECE2001", "EIE2001"]]


def test_quota_text_is_a_note_not_a_rule():
    r = parse("Students are allowed to take a maximum of two University GE courses in each term")
    assert r["prereq"] == [] and r["notes"] and not r["check"]


def test_unexpandable_rule_is_flagged_not_enforced():
    text = " or ".join(f"(ENL1001&ENL1002&ENL1003&ENG100{i})" for i in range(1, 6))
    r = parse(text)
    assert r["prereq"] == [] and any("too large" in c for c in r["check"])
