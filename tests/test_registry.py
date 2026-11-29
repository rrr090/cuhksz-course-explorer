"""Study-scheme PDF downloader: which files, their names, and what happens to bad downloads."""
import json

from cuhksz_courses.registry import download, pdf_name, scheme_sources

URL = "https://registry.cuhk.edu.cn/sites/default/files/2025-08/Study%20Scheme%20-%20APSY_2025-26%20and%20thereafter_1.pdf"


def make_root(tmp_path):
    d = tmp_path / "data" / "schemes"
    d.mkdir(parents=True)
    (d / "apsy.json").write_text(json.dumps({"source": URL}))
    (d / "cse.json").write_text(json.dumps({"source": "https://registry.cuhk.edu.cn/files/cse.pdf"}))
    (d / "hand.json").write_text(json.dumps({"source": "typed in by hand"}))
    return tmp_path


class FakeFetcher:
    def __init__(self, bodies):
        self.bodies, self.calls = bodies, []

    def download(self, url, dest):
        self.calls.append(url)
        status, body = self.bodies[url]
        if status == 200:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(body)
        return status


def test_names_and_sources(tmp_path):
    assert pdf_name(URL) == "Study Scheme - APSY_2025-26 and thereafter_1.pdf"
    root = make_root(tmp_path)
    assert [(s["id"], s["file"]) for s in scheme_sources(root)] == [
        ("apsy", "Study Scheme - APSY_2025-26 and thereafter_1.pdf"), ("cse", "cse.pdf")]


def test_download_keeps_pdfs_drops_error_pages_and_skips_existing(tmp_path):
    root = make_root(tmp_path)
    cse = "https://registry.cuhk.edu.cn/files/cse.pdf"
    f = FakeFetcher({URL: (200, b"%PDF-1.7 ..."), cse: (200, b"<html>maintenance</html>")})
    log = []
    stats = download(f, root, log=log.append)
    assert stats == {"ok": 1, "skipped": 0, "failed": 1}
    out = root / "raw" / "schemes"
    assert (out / "Study Scheme - APSY_2025-26 and thereafter_1.pdf").read_bytes().startswith(b"%PDF")
    assert not (out / "cse.pdf").exists()
    assert any("not a PDF" in line for line in log)
    # second run: the good file is skipped, only the failed one is tried again
    f.calls.clear()
    assert download(f, root, log=log.append) == {"ok": 0, "skipped": 1, "failed": 1}
    assert f.calls == [cse]


def test_download_only_some_and_report_unknown(tmp_path):
    root = make_root(tmp_path)
    f = FakeFetcher({URL: (404, b"")})
    log = []
    assert download(f, root, ids=["apsy", "nope"], log=log.append) == {"ok": 0, "skipped": 0, "failed": 1}
    assert log[0] == "no scheme with a registry PDF: nope"
    assert "HTTP 404" in log[1]
