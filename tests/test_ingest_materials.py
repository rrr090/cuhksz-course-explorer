import json
import pathlib

from cuhksz_courses.ingest_materials import MAX_EXTRACT_BYTES, bb_pages, extract_file, ingest_course


def test_code_and_text_files(tmp_path: pathlib.Path):
    (tmp_path / "a.py").write_text("print('hi')\n", encoding="utf-8")
    (tmp_path / "n.md").write_text("# notes", encoding="utf-8")
    assert extract_file(tmp_path / "a.py")["kind"] == "code"
    assert extract_file(tmp_path / "n.md")["text"] == "# notes"


def test_notebook_cells_are_joined(tmp_path: pathlib.Path):
    nb = {"cells": [{"source": ["import numpy as np\n", "x = 1"]}, {"source": ["# Title"]}]}
    (tmp_path / "lab.ipynb").write_text(json.dumps(nb), encoding="utf-8")
    assert extract_file(tmp_path / "lab.ipynb")["text"] == "import numpy as np\nx = 1\n\n# Title"


def test_large_files_are_listed_not_extracted(tmp_path: pathlib.Path):
    big = tmp_path / "textbook.pdf"
    with big.open("wb") as f:
        f.seek(MAX_EXTRACT_BYTES + 1)
        f.write(b"\0")
    rec = extract_file(big)
    assert rec["kind"] == "large-pdf" and rec["text"] == ""


def test_bb_pages_and_course_ingest(tmp_path: pathlib.Path):
    tree = {"tree": [{"title": "Information", "body": "<p>Assessment: <b>40%</b> final</p>", "children": [
        {"title": "Week1", "body": None, "children": []}]}]}
    (tmp_path / "data" / "bb").mkdir(parents=True)
    (tmp_path / "data" / "bb" / "tree-MAT1001.json").write_text(json.dumps(tree), encoding="utf-8")
    (tmp_path / "materials" / "MAT1001").mkdir(parents=True)
    (tmp_path / "materials" / "MAT1001" / "x.txt").write_text("limits", encoding="utf-8")
    pages = bb_pages(tmp_path / "data" / "bb" / "tree-MAT1001.json")
    assert pages == [{"source": "bb:Information", "kind": "bb-page", "pages": None, "text": "Assessment:\n40%\nfinal"}]
    records = ingest_course(tmp_path, "MAT1001")
    assert [r["source"] for r in records] == ["materials/MAT1001/x.txt", "bb:Information"]
    assert all("chars" in r for r in records)
