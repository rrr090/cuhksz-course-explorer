import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from cuhksz_courses.web import keepalive


def test_target_url_uses_render_url_and_can_be_disabled():
    assert keepalive.target_url({}) is None
    assert keepalive.target_url({"RENDER_EXTERNAL_URL": "https://x.onrender.com/"}) == "https://x.onrender.com/api/health"
    assert keepalive.target_url({"COURSES_KEEPALIVE_URL": "https://a.example", "RENDER_EXTERNAL_URL": "https://b"}) == "https://a.example/api/health"
    assert keepalive.target_url({"RENDER_EXTERNAL_URL": "http://insecure"}) is None
    assert keepalive.target_url({"RENDER_EXTERNAL_URL": "https://x", "COURSES_KEEPALIVE": "off"}) is None
    assert keepalive.start(env={}) is None


def test_ping_hits_health_and_survives_errors():
    hits = []

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            self.send_response(200)
            self.end_headers()

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.handle_request, daemon=True).start()
    assert keepalive.ping(f"http://127.0.0.1:{srv.server_port}/api/health")
    assert hits == ["/api/health"]
    srv.server_close()
    logs = []
    assert not keepalive.ping("http://127.0.0.1:1/api/health", log=logs.append, timeout=2)
    assert logs and "failed" in logs[0]
