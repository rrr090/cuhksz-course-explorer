import pathlib

from cuhksz_courses.receive import safe_target

ALLOWED = ("data/bb", "materials")


def test_safe_target_accepts_paths_under_allowed_roots(tmp_path: pathlib.Path):
    assert safe_target(tmp_path, ALLOWED, "data/bb/catalog.json") == (tmp_path / "data/bb/catalog.json").resolve()
    assert safe_target(tmp_path, ALLOWED, "materials/MAT1001/Week1/notes.pdf") is not None
    assert safe_target(tmp_path, ALLOWED, "materials\\AIE1001\\a.py") is not None


def test_safe_target_rejects_escapes_and_other_folders(tmp_path: pathlib.Path):
    for bad in ["", "materials", "data/bb", "../x", "materials/../src/evil.py", "src/cuhksz_courses/cli.py",
                "materials/./a", "/etc/passwd", "data/scheme.json", "materials//a"]:
        assert safe_target(tmp_path, ALLOWED, bad) is None, bad
