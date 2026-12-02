"""Website server: login gate, catalogue API, static file rules. Uses a tiny fake project."""
import json
import re
import time

import pytest
from fastapi.testclient import TestClient

from cuhksz_courses.web import auth
from cuhksz_courses.web.server import create_app
from cuhksz_courses.web.settings import Settings


def course(subject, nbr, title, req="", group="School of Data Science"):
    return {"key": subject + nbr, "code": subject + nbr, "subject": subject, "nbr": nbr, "title": title,
            "career": "Undergraduate", "units": 3.0, "grading": "Graded", "components": [], "academic_group": group,
            "academic_org": group, "enrollment_requirement": req, "attributes": "Medium of Instruction: English",
            "description": f"About {title}.", "subject_name": subject, "outline": None}


@pytest.fixture()
def root(tmp_path):
    snap = tmp_path / "data" / "sis" / "2026-11-26"
    snap.mkdir(parents=True)
    courses = {c["key"]: c for c in [course("MAT", "2040", "Linear Algebra"),
                                     course("DDA", "4220", "Deep Learning", "Prerequisite: MAT2040 or MAT2041")]}
    (snap / "catalog.json").write_text(json.dumps({"courses": courses}), encoding="utf-8")
    app = tmp_path / "app"
    app.mkdir()
    for name, text in {"index.html": "<h1>app</h1>", "login.html": "<h1>login</h1>", "app.js": "//js",
                       "data.json": json.dumps({"secret": True, "enrolled": [{"code": "AIE1001"}],
                                              "courses": {"AIE1001": {"materials": [{"source": "materials/AIE1001/hw.pdf"}]}}}), "rules.test.js": "//t"}.items():
        (app / name).write_text(text, encoding="utf-8")
    return tmp_path


def make(root, **kw):
    s = Settings(root=root, secret="test-secret", cookie_secure=False, **kw)
    logs = []
    return TestClient(create_app(s, log=logs.append)), logs


def login(client, logs, email="student@link.cuhk.edu.cn"):
    r = client.post("/api/auth/start", json={"email": email})
    assert r.status_code == 200, r.text
    code = re.search(r"(\d{6})", logs[-1]).group(1)
    r = client.post("/api/auth/verify", json={"code": code})
    assert r.status_code == 200, r.text
    return code


def test_everything_but_login_needs_a_session(root):
    c, _ = make(root)
    assert c.get("/", follow_redirects=False).headers["location"] == "/login.html"
    assert c.get("/login.html").status_code == 200
    assert c.get("/app.js").status_code == 200  # code only, no data
    for path in ("/api/catalog", "/api/course/MAT2040", "/api/ai", "/api/me"):
        assert c.get(path).status_code == 401, path


def test_visitors_get_the_welcome_page(root):
    (root / "app" / "welcome.html").write_text("<h1>welcome</h1>", encoding="utf-8")
    (root / "app" / "img").mkdir()
    (root / "app" / "img" / "home.webp").write_bytes(b"RIFF")
    c, logs = make(root)
    r = c.get("/", follow_redirects=False)
    assert r.status_code == 200 and "welcome" in r.text
    assert c.get("/welcome.html").status_code == 200
    assert c.get("/img/home.webp").status_code == 200
    assert c.get("/api/catalog").status_code == 401
    login(c, logs)
    assert "app" in c.get("/").text


def test_login_flow_then_catalogue(root):
    c, logs = make(root)
    login(c, logs)
    assert c.get("/api/me").json()["email"] == "student@link.cuhk.edu.cn"
    cat = c.get("/api/catalog")
    assert cat.status_code == 200 and cat.json()["count"] == 2
    dl = next(x for x in cat.json()["courses"] if x["code"] == "DDA4220")
    assert dl["prereq"] == [["MAT2040", "MAT2041"]]
    assert c.get("/api/catalog", headers={"If-None-Match": cat.headers["etag"]}).status_code == 304
    assert c.get("/api/course/dda4220").json()["title"] == "Deep Learning"
    assert c.get("/api/course/XXX0000").status_code == 404
    assert c.get("/").status_code == 200
    c.post("/api/auth/logout")
    assert c.get("/api/me").status_code == 401


def test_only_campus_addresses(root):
    c, logs = make(root)
    for bad in ("someone@gmail.com", "x@link.cuhk.edu.cn.evil.com", "not-an-email", "a@evilcuhk.edu.cn"):
        assert c.post("/api/auth/start", json={"email": bad}).status_code == 400, bad
    assert logs == []


def test_wrong_code_and_attempt_cap(root):
    c, logs = make(root)
    c.post("/api/auth/start", json={"email": "s@link.cuhk.edu.cn"})
    code = re.search(r"(\d{6})", logs[-1]).group(1)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(auth.MAX_ATTEMPTS):
        assert c.post("/api/auth/verify", json={"code": wrong}).status_code == 400
    assert c.post("/api/auth/verify", json={"code": code}).status_code == 429  # locked even with the right code


def test_code_requests_are_throttled(root):
    c, _ = make(root)
    assert c.post("/api/auth/start", json={"email": "s@link.cuhk.edu.cn"}).status_code == 200
    assert c.post("/api/auth/start", json={"email": "s@link.cuhk.edu.cn"}).status_code == 429


def test_test_login_needs_no_email(root):
    c, logs = make(root, demo_code="482913")
    for _ in range(3):  # shared account: no per-address throttle
        r = c.post("/api/auth/start", json={"email": " 000000000@LINK.cuhk.edu.cn "})
        assert r.status_code == 200 and r.json() == {"sent": False, "email": "000000000@link.cuhk.edu.cn", "demo": True}
    assert logs == []  # no email sent
    assert c.post("/api/auth/verify", json={"code": "111111"}).status_code == 400
    assert c.post("/api/auth/verify", json={"code": "482 913"}).status_code == 200
    me = c.get("/api/me").json()
    assert me["email"] == "000000000@link.cuhk.edu.cn" and me["demo"] is True
    assert c.get("/api/catalog").status_code == 200


def test_test_login_is_off_without_a_code(root):
    c, logs = make(root)
    assert c.post("/api/auth/start", json={"email": "000000000@link.cuhk.edu.cn"}).json()["sent"] is True
    assert re.search(r"\d{6}", logs[-1])  # an ordinary emailed code
    assert Settings(root=root, demo_code="").is_demo("000000000@link.cuhk.edu.cn") is False


def test_json_required_for_posts(root):
    c, _ = make(root)
    r = c.post("/api/auth/start", content="email=s@link.cuhk.edu.cn", headers={"content-type": "application/x-www-form-urlencoded"})
    assert r.status_code == 415


def test_data_files_and_traversal_never_served(root):
    c, logs = make(root)
    login(c, logs)
    for path in ("/data.json", "/rules.test.js", "/../data/sis/2026-11-26/catalog.json", "/%2e%2e/data/scheme.json"):
        assert c.get(path).status_code == 404, path


def test_forged_and_expired_tokens(root):
    secret = "test-secret"
    tok = auth.new_session(secret, "a@link.cuhk.edu.cn")
    assert auth.unsign(tok, secret, "session")["email"] == "a@link.cuhk.edu.cn"
    assert auth.unsign(tok, "other", "session") is None
    assert auth.unsign(tok, secret, "challenge") is None  # purpose is bound into the MAC
    old = auth.sign({"email": "a@link.cuhk.edu.cn", "exp": int(time.time()) - 1}, secret, "session")
    assert auth.unsign(old, secret, "session") is None
    c, _ = make(root)
    c.cookies.set(auth.SESSION_COOKIE, tok[:-2] + "xx")
    assert c.get("/api/me").status_code == 401


def test_auth_off_for_local_use(root):
    c, _ = make(root, auth=False)
    assert c.get("/api/me").json()["email"] == "local@localhost"


def test_owner_data_is_stripped_when_login_is_on(root):
    c, logs = make(root)
    login(c, logs)
    d = c.get("/api/ai").json()
    assert d["enrolled"] == [] and d["courses"]["AIE1001"]["materials"] == [] and d["secret"] is True
    local, _ = make(root, auth=False)
    assert local.get("/api/ai").json()["enrolled"] == [{"code": "AIE1001"}]


class FakeLLM:
    """Stands in for DeepSeek: replays scripted replies, records what it was sent."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.sent = []

    def chat(self, messages, **kw):
        self.sent.append((messages, kw))
        return self.replies.pop(0)


def scheme_file(root):
    d = root / "data" / "schemes"
    d.mkdir(parents=True, exist_ok=True)
    (d / "dsx.json").write_text(json.dumps({"format": 1, "id": "dsx", "programme": "Data Stuff", "school": "SDS", "kind": "single",
        "cohort": "2026-27", "source": "x", "variant_label": None,
        "variants": [{"id": "default", "label": "Data Stuff", "total_units": 6, "blocks": [
            {"id": "req", "label": "Required", "units": 6, "rule": "all", "courses": [["MAT2040"], ["DDA4220"]]}]}]}), encoding="utf-8")


def test_schemes_and_search(root):
    scheme_file(root)
    c, logs = make(root)
    assert c.get("/api/schemes").status_code == 401
    login(c, logs)
    idx = c.get("/api/schemes").json()["schemes"]
    assert idx[0]["id"] == "dsx" and idx[0]["variants"][0]["total_units"] == 6
    assert c.get("/api/scheme/dsx").json()["variants"][0]["blocks"][0]["id"] == "req"
    assert c.get("/api/scheme/nope").status_code == 404
    hits = c.get("/api/search", params={"q": "deep learning"}).json()["hits"]
    assert hits[0]["code"] == "DDA4220"


def test_advisor_needs_a_key(root):
    c, logs = make(root)
    login(c, logs)
    assert c.get("/api/me").json()["advisor"] is False
    r = c.post("/api/advisor/refine", json={"context": {}, "candidates": [{"code": "MAT2040"}]})
    assert r.status_code == 503


def test_advisor_refine_keeps_only_valid_picks(root):
    s = Settings(root=root, secret="test-secret", cookie_secure=False)
    reply = {"content": json.dumps({"picks": [
        {"code": "MAT2040", "reason": "needed first"},
        {"code": "DDA4220", "reason": "fun"},            # a candidate, but prerequisites not met
        {"code": "FAKE1234", "reason": "invented"}],     # not a candidate
        "summary": "ok", "alternatives": [], "questions": []})}
    llm = FakeLLM(reply)
    logs = []
    c = TestClient(create_app(s, log=logs.append, llm=llm))
    login(c, logs)
    assert c.get("/api/me").json()["advisor"] is True
    body = {"context": {"programme": "Data Stuff", "taken": [], "max_units": 12},
            "candidates": [{"code": "MAT2040", "title": "Linear Algebra", "units": 3}, {"code": "DDA4220", "units": 3}]}
    r = c.post("/api/advisor/refine", json=body)
    assert r.status_code == 200, r.text
    out = r.json()
    assert [p["code"] for p in out["picks"]] == ["MAT2040"]
    assert any("DDA4220" in d and "needs" in d for d in out["dropped"])
    assert any("FAKE1234" in d for d in out["dropped"])
    prompt = llm.sent[0][0][1]["content"]
    assert "MAT2040 | Linear Algebra" in prompt and llm.sent[0][1]["json_mode"] is True


def test_advisor_chat_runs_tools_then_returns_plan(root):
    s = Settings(root=root, secret="test-secret", cookie_secure=False)
    tool_call = {"content": "", "tool_calls": [{"id": "t1", "type": "function",
                 "function": {"name": "search_courses", "arguments": json.dumps({"query": "linear algebra"})}}]}
    final = {"content": "Take linear algebra first.\n```plan\n{\"picks\": [{\"code\": \"MAT2040\", \"reason\": \"base\"}]}\n```"}
    llm = FakeLLM(tool_call, final)
    logs = []
    c = TestClient(create_app(s, log=logs.append, llm=llm))
    login(c, logs)
    r = c.post("/api/advisor/chat", json={"messages": [{"role": "user", "content": "what should I take?"}],
                                          "context": {"taken": []}, "candidates": [{"code": "MAT2040", "units": 3}]})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["reply"] == "Take linear algebra first."
    assert out["plan"]["picks"][0]["code"] == "MAT2040"
    tool_msg = llm.sent[1][0][-1]
    assert tool_msg["role"] == "tool" and "MAT2040" in tool_msg["content"] and '"eligible": true' in tool_msg["content"]


def test_advisor_daily_cap(root):
    s = Settings(root=root, secret="test-secret", cookie_secure=False, advisor_per_user_day=1)
    reply = {"content": json.dumps({"picks": [], "summary": ""})}
    logs = []
    c = TestClient(create_app(s, log=logs.append, llm=FakeLLM(reply, reply)))
    login(c, logs)
    body = {"context": {}, "candidates": [{"code": "MAT2040"}]}
    assert c.post("/api/advisor/refine", json=body).status_code == 200
    assert c.post("/api/advisor/refine", json=body).status_code == 429


def test_client_ip_uses_forwarded_for_only_when_trusted():
    from types import SimpleNamespace

    from cuhksz_courses.web.server import client_ip
    req = SimpleNamespace(headers={"x-forwarded-for": "203.0.113.7, 10.0.0.1"}, client=SimpleNamespace(host="10.0.0.1"))
    assert client_ip(req, trust_proxy=True) == "203.0.113.7"
    assert client_ip(req, trust_proxy=False) == "10.0.0.1"


def test_bundle_has_no_personal_data(tmp_path):
    from pathlib import Path

    from cuhksz_courses.bundle import build
    root = Path(__file__).resolve().parents[1]
    if not any((root / "data" / "sis").glob("*/catalog.json")) or not (root / "app" / "data.json").exists():
        pytest.skip("needs the local SIS snapshot and app/data.json")
    out = build(root, tmp_path / "deploy")
    data = json.loads((out / "app" / "data.json").read_text(encoding="utf-8"))
    assert data["enrolled"] == [] and not any(c.get("materials") for c in data["courses"].values())
    assert (out / "Dockerfile").exists() and (out / "data" / "schemes" / "cse.json").exists()
    assert not list(out.rglob("*.test.js")) and not (out / "raw").exists() and not (out / "materials").exists()
    sis = list((out / "data" / "sis").rglob("*"))
    assert {p.name for p in sis if p.is_file()} <= {"catalog.json", "requirements.json", "timetable.json"}
    for p in sis:
        if p.name == "timetable.json":
            assert "instructor" not in p.read_text(encoding="utf-8")


def test_timetable_serves_one_term_without_names(root):
    snap = root / "data" / "sis" / "2026-11-26"
    sec = lambda nbr, name, mtgs: {"class_nbr": nbr, "section": name, "component": name.split("-")[1], "days_times": "",
                                   "room": "", "instructor": "Some TUTOR", "status": "Open", "enrolled": 5, "capacity": 9,
                                   "meetings": [{"day": d, "start": s, "end": e, "room": r} for d, s, e, r in mtgs]}
    classes = {"parsed_at": "2026-12-02T19:45:52", "terms": {
        "2025-26_Term_2": {"label": "2025-26 Term 2", "courses": {"MAT2040": {"title": "Linear Algebra", "sections": [
            sec("3001", "L01-LEC", [(0, 510, 620, "A101"), (2, 510, 620, "A101")]),
            sec("3002", "LAB1-LAB", [(4, 900, 1070, "B518"), (4, 900, 1070, "B519")]),
            sec("3003", "T01-TUT", [])]}}},
        "2026-27_Term_2": {"label": "2026-27 Term 2", "courses": {"DDA4220": {"title": "Deep Learning", "sections": []}}}}}
    (snap / "classes.json").write_text(json.dumps(classes), encoding="utf-8")
    c, logs = make(root)
    assert c.get("/api/timetable").status_code == 401
    login(c, logs)
    r = c.get("/api/timetable")
    d = r.json()
    assert d["term"] == "2025-26 Term 2" and d["sample"] is True and list(d["courses"]) == ["MAT2040"]
    secs = {s["sec"]: s for s in d["courses"]["MAT2040"]["sections"]}
    assert secs["L01-LEC"]["m"] == [[0, 510, 620, "A101"], [2, 510, 620, "A101"]]
    assert secs["LAB1-LAB"]["m"] == [[4, 900, 1070, "B518 / B519"]]  # one lab in two rooms is one meeting
    assert secs["T01-TUT"]["m"] == [] and secs["T01-TUT"]["comp"] == "TUT"
    assert "TUTOR" not in r.text and "enrolled" not in r.text
    assert c.get("/api/timetable", headers={"If-None-Match": r.headers["etag"]}).status_code == 304


def test_timetable_missing_is_404(root):
    c, logs = make(root)
    login(c, logs)
    assert c.get("/api/timetable").status_code == 404
