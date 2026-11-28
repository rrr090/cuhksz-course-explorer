"""Extract text from course materials so course profiles can be written from them.

Inputs:
  materials/<CODE>/**         files from enrolled Blackboard courses or dropped in by hand
  data/bb/tree-<CODE>.json    Blackboard content trees; document bodies are HTML text

Output: data/text/<CODE>.jsonl, one record per source:
  {"source": relative path or "bb:<item title path>", "kind": "pdf|pptx|code|text|bb-page",
   "pages": n, "chars": n, "text": "..."}

Big files (textbooks) are only listed, not extracted: their text adds nothing a
profile needs and takes minutes to parse.
"""
from __future__ import annotations

import json
import logging
import pathlib

from bs4 import BeautifulSoup

# pdfminer logs a warning for every odd colour operator in lecture slides.
logging.getLogger("pdfminer").setLevel(logging.ERROR)

MAX_EXTRACT_BYTES = 25_000_000
CODE_EXT = {".py", ".ipynb", ".m", ".r", ".c", ".cpp", ".java", ".js"}
TEXT_EXT = {".txt", ".md", ".csv"}


def pdf_text(path: pathlib.Path) -> tuple[str, int]:
    import pdfplumber

    with pdfplumber.open(path) as doc:
        pages = [p.extract_text() or "" for p in doc.pages]
    return "\n\f".join(pages), len(pages)


def pptx_text(path: pathlib.Path) -> tuple[str, int]:
    from pptx import Presentation

    deck = Presentation(str(path))
    slides = []
    for slide in deck.slides:
        parts = [shape.text_frame.text for shape in slide.shapes if shape.has_text_frame and shape.text_frame.text.strip()]
        slides.append("\n".join(parts))
    return "\n\f".join(slides), len(slides)


def html_text(html: str) -> str:
    return BeautifulSoup(html, "html.parser").get_text("\n", strip=True)


def extract_file(path: pathlib.Path) -> dict:
    ext = path.suffix.lower()
    size = path.stat().st_size
    record = {"kind": ext.lstrip(".") or "file", "bytes": size, "pages": None, "text": ""}
    if size > MAX_EXTRACT_BYTES:
        record["kind"] = "large-" + record["kind"]
        record["note"] = "too large to extract (probably a textbook); listed only"
        return record
    if ext == ".pdf":
        record["text"], record["pages"] = pdf_text(path)
    elif ext == ".pptx":
        record["text"], record["pages"] = pptx_text(path)
    elif ext == ".ipynb":
        nb = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        record["kind"] = "code"
        record["text"] = "\n\n".join("".join(c.get("source", [])) for c in nb.get("cells", []))
    elif ext in CODE_EXT:
        record["kind"] = "code"
        record["text"] = path.read_text(encoding="utf-8", errors="replace")
    elif ext in TEXT_EXT:
        record["kind"] = "text"
        record["text"] = path.read_text(encoding="utf-8", errors="replace")
    else:
        record["note"] = "unsupported type; listed only"
    return record


def bb_pages(tree_path: pathlib.Path) -> list[dict]:
    """Text of Blackboard document items (announcement-like pages, assessment schemes...)."""
    data = json.loads(tree_path.read_text(encoding="utf-8"))
    out = []

    def walk(nodes, trail):
        for n in nodes:
            here = [*trail, n.get("title") or "untitled"]
            if n.get("body"):
                text = html_text(n["body"])
                if text:
                    out.append({"source": "bb:" + " / ".join(here), "kind": "bb-page", "pages": None, "text": text})
            walk(n.get("children") or [], here)

    walk(data.get("tree") or [], [])
    return out


def ingest_course(root: pathlib.Path, code: str) -> list[dict]:
    records = []
    folder = root / "materials" / code
    if folder.exists():
        for path in sorted(p for p in folder.rglob("*") if p.is_file()):
            rec = extract_file(path)
            rec["source"] = path.relative_to(root).as_posix()
            records.append(rec)
    tree = root / "data" / "bb" / f"tree-{code}.json"
    if tree.exists():
        records.extend(bb_pages(tree))
    for r in records:
        r["chars"] = len(r["text"])
    return records


def courses_with_material(root: pathlib.Path) -> list[str]:
    codes = {p.name for p in (root / "materials").glob("*") if p.is_dir()}
    codes |= {p.stem.removeprefix("tree-") for p in (root / "data" / "bb").glob("tree-*.json")}
    return sorted(codes)


def write_course(root: pathlib.Path, code: str, records: list[dict]) -> pathlib.Path:
    out = root / "data" / "text" / f"{code}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return out
