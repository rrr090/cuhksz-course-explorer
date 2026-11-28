"""Local receiver for data collected in the user's logged-in browser tab.

The Blackboard page can't save files reliably (script-started downloads are
blocked), so collector scripts running in that tab POST to this server:

    POST http://127.0.0.1:<port>/save?path=<relative path>
    header X-Token: <token printed at start-up>
    body: raw bytes

Safety: binds to 127.0.0.1 only, requires the token, and writes only below
the allowed roots (data/bb/ and materials/). Existing files are kept unless
the request sets ?overwrite=1.
"""
from __future__ import annotations

import pathlib
import secrets
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

MAX_BYTES = 200_000_000
ALLOWED_ORIGINS = ("https://bb.cuhk.edu.cn",)


def safe_target(root: pathlib.Path, allowed: tuple[str, ...], rel: str) -> pathlib.Path | None:
    """Resolve `rel` under `root`; refuse anything outside the allowed sub-folders."""
    rel = rel.replace("\\", "/").lstrip("/")
    if not rel or any(part in ("", ".", "..") for part in rel.split("/")):
        return None
    target = (root / rel).resolve()
    for a in allowed:
        base = (root / a).resolve()
        if target.is_relative_to(base) and target != base:
            return target
    return None


def make_handler(root: pathlib.Path, allowed: tuple[str, ...], token: str, log: list[str]):
    class Handler(BaseHTTPRequestHandler):
        def _cors(self) -> None:
            origin = self.headers.get("Origin", "")
            if origin in ALLOWED_ORIGINS:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "X-Token, Content-Type")
                self.send_header("Access-Control-Allow-Private-Network", "true")

        def _reply(self, code: int, text: str) -> None:
            self.send_response(code)
            self._cors()
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(text.encode("utf-8"))

        def do_OPTIONS(self) -> None:  # CORS / private-network preflight
            self.send_response(204)
            self._cors()
            self.end_headers()

        def do_GET(self) -> None:
            """GET /exists?path=...: lets collectors skip slow downloads of files already saved."""
            url = urlparse(self.path)
            if url.path != "/exists":
                return self._reply(404, "unknown endpoint")
            if not secrets.compare_digest((parse_qs(url.query).get("token") or [""])[0], token):
                return self._reply(403, "bad token")
            target = safe_target(root, allowed, (parse_qs(url.query).get("path") or [""])[0])
            self._reply(200, "yes" if target is not None and target.exists() else "no")

        def do_POST(self) -> None:
            url = urlparse(self.path)
            if url.path != "/save":
                return self._reply(404, "unknown endpoint")
            if not secrets.compare_digest(self.headers.get("X-Token", ""), token):
                return self._reply(403, "bad token")
            q = parse_qs(url.query)
            target = safe_target(root, allowed, (q.get("path") or [""])[0])
            if target is None:
                return self._reply(400, "path not allowed")
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > MAX_BYTES:
                return self._reply(413, "bad size")
            body = self.rfile.read(length)
            if target.exists() and (q.get("overwrite") or ["0"])[0] != "1":
                return self._reply(200, "exists")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
            rel = target.relative_to(root).as_posix()
            log.append(rel)
            print(f"saved {rel} ({len(body):,} bytes)", flush=True)
            self._reply(200, "saved")

        def log_message(self, *args) -> None:  # keep the console to one line per file
            pass

    return Handler


def serve(root: pathlib.Path, port: int, allowed: tuple[str, ...] = ("data/bb", "materials"), token: str | None = None) -> None:
    token = token or secrets.token_urlsafe(16)
    # File names are often Chinese; a cp125x log must not crash the handler.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    log: list[str] = []
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(root, allowed, token, log))
    print(f"Receiving on http://127.0.0.1:{port}  token={token}  roots={', '.join(allowed)}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        print(f"Stopped. {len(log)} file(s) saved.", flush=True)
