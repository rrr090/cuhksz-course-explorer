"""Download the study-scheme PDFs from the registry site (registry.cuhk.edu.cn, public).

Every data/schemes/<id>.json records the PDF it was converted from in its "source"
field. This saves those PDFs to raw/schemes/ (git-ignored), so anyone can check a
conversion against the original or redo it when the registry publishes a new version:

    uv run cuhksz-courses schemes fetch            # all 40
    uv run cuhksz-courses schemes fetch ai cse     # some
    uv run cuhksz-courses schemes fetch --list     # only show what would be downloaded

Files already on disk are skipped. A download that is not a PDF (an error page) is discarded.
"""
from __future__ import annotations

import json
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlparse

PDF_MAGIC = b"%PDF"


def pdf_name(url: str) -> str:
    """The file name the registry gave the PDF, decoded ('Study%20Scheme%20-%20APSY...pdf' -> 'Study Scheme - APSY...pdf')."""
    return unquote(PurePosixPath(urlparse(url).path).name)


def scheme_sources(root: Path) -> list[dict]:
    """[{id, url, file}] for every scheme file whose source is a registry PDF."""
    out = []
    for f in sorted((root / "data" / "schemes").glob("*.json")):
        source = json.loads(f.read_text(encoding="utf-8")).get("source", "")
        if source.lower().split("?")[0].endswith(".pdf"):
            out.append({"id": f.stem, "url": source, "file": pdf_name(source)})
    return out


def is_pdf(path: Path) -> bool:
    try:
        with path.open("rb") as fh:
            return fh.read(4) == PDF_MAGIC
    except OSError:
        return False


def download(fetcher, root: Path, out: Path | None = None, ids: list[str] | None = None, log=print) -> dict:
    """Fetch the PDFs into ``out`` (default raw/schemes/). Returns counts: ok, skipped, failed."""
    out = out or root / "raw" / "schemes"
    wanted = scheme_sources(root)
    if ids:
        unknown = sorted(set(ids) - {s["id"] for s in wanted})
        if unknown:
            log(f"no scheme with a registry PDF: {', '.join(unknown)}")
        wanted = [s for s in wanted if s["id"] in ids]
    stats = {"ok": 0, "skipped": 0, "failed": 0}
    for s in wanted:
        dest = out / s["file"]
        if is_pdf(dest):
            stats["skipped"] += 1
            continue
        status = fetcher.download(s["url"], dest)
        if status == 200 and is_pdf(dest):
            stats["ok"] += 1
            log(f"  {s['id']}: {s['file']}")
            continue
        if dest.exists():
            dest.unlink()  # an HTML error page saved as .pdf
        stats["failed"] += 1
        why = {-1: "robots.txt forbids it", 0: "network error"}.get(status, f"HTTP {status}" if status != 200 else "not a PDF")
        log(f"  ! {s['id']}: {why} ({s['url']})")
    return stats
