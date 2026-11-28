import json
import pathlib

from cuhksz_courses.export import build
from cuhksz_courses.vault import TAIL_MARKER, build_vault

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_vault_builds_and_keeps_my_notes(tmp_path: pathlib.Path):
    data = build(ROOT)
    n = build_vault(data, tmp_path)
    assert n > 90
    note = tmp_path / "Courses" / "DDA4220 Deep Learning and Applications.md"
    text = note.read_text(encoding="utf-8")
    assert text.startswith("---\ncode: DDA4220\n")
    assert "[[AI Theory and Technology]]" in (tmp_path / "00 Start here.md").read_text(encoding="utf-8")
    note.write_text(text.replace(f"{TAIL_MARKER}\n\n- \n", f"{TAIL_MARKER}\n\n- ask seniors about the project\n"), encoding="utf-8")
    build_vault(data, tmp_path)
    assert "ask seniors about the project" in note.read_text(encoding="utf-8")


def test_export_has_roles_for_every_scheme_course():
    data = build(ROOT)
    for code, c in data["courses"].items():
        if code != "FREE":  # the free-elective placeholder fills no named requirement
            assert c["roles"], code
    json.dumps(data)  # serialisable


def test_guide_title_matching():
    from cuhksz_courses.export import guide_matches

    assert guide_matches("Operating Systems", "CSC3150 Operating System")
    assert guide_matches("Optimization", "MAT3007 Optimization I & MAT3220 Optimization II")
    assert guide_matches("Natural Language Processing", "CSC4100/CSC6052/DDA6307/MDS6002 Natural Language Processing")
    assert not guide_matches("Analytical Chemistry", "CHM2210 Inorganic Chemistry")
    assert not guide_matches("Introduction to Embedded Systems", "ECE3080 Microprocessor and Computer Systems")


def test_prerequisites_come_only_from_sis():
    data = build(ROOT)
    for code, c in data["courses"].items():
        if c["sis"] is None:
            assert code not in data["prereqs"], code
            assert "prereq_groups" not in (c["profile"] or {}) and "prereqs" not in (c["profile"] or {}), code
        elif code in data["prereqs"]:
            assert data["prereqs"][code] == c["sis"]["prereq"]
