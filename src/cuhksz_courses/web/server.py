"""FastAPI app: login gate, catalogue API, the static front end.

Run locally:   uv run cuhksz-courses web            (login code printed in this terminal)
No login:      COURSES_AUTH=off ... (only allowed on 127.0.0.1)
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel

from cuhksz_courses import insights
from cuhksz_courses.schemes import load_all, summary
from cuhksz_courses.web import advisor as adv
from cuhksz_courses.web import auth, keepalive, timetable
from cuhksz_courses.web.catalog import Catalog
from cuhksz_courses.web.mail import send_code
from cuhksz_courses.web.settings import Settings

PUBLIC_PAGES = {"login.html", "welcome.html"}
STATIC_TYPES = {".js", ".css", ".svg", ".png", ".webp", ".gif", ".jpg", ".ico", ".woff2"}
NEVER_SERVE = {"data.json", "package.json"}


class StartBody(BaseModel):
    email: str


class VerifyBody(BaseModel):
    code: str


class AdvisorBody(BaseModel):
    context: dict = {}
    candidates: list = []
    messages: list = []


def _log(message: str) -> None:
    print(message, flush=True)


def create_app(settings: Settings, catalog: Catalog | None = None, log=_log, llm: adv.DeepSeek | None = None) -> FastAPI:
    app = FastAPI(title="CUHK-SZ Course Explorer", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app_dir = settings.root / "app"
    state = {"catalog": catalog}
    throttle = auth.Throttle()
    limits = adv.Limits(settings.advisor_per_user_day, settings.advisor_global_day)
    search_limits = adv.Limits(60, 3000)  # smart search: one short DeepSeek call per new query
    rewrites: dict[str, dict] = {}  # query -> expansion, shared by all users (oldest dropped past 500)
    if llm is None and settings.deepseek_key:
        llm = adv.DeepSeek(settings.deepseek_key, settings.deepseek_model, base_url=settings.deepseek_url)
    if settings.secret_was_generated:
        log("warning: COURSES_SECRET not set; sessions end when the server restarts")

    def get_catalog() -> Catalog:
        if state["catalog"] is None:
            state["catalog"] = Catalog(settings.root)
        return state["catalog"]

    def get_schemes() -> dict:
        if "schemes" not in state:
            state["schemes"] = load_all(settings.root)
        return state["schemes"]

    def get_search() -> adv.Search:
        if "search" not in state:
            cat = get_catalog()
            state["search"] = adv.Search({k: v for k, v in cat.full.items() if v.get("career") == "Undergraduate"})
        return state["search"]

    def quota_key(email: str, request: Request) -> str:
        return f"{email}|{client_ip(request, settings.trust_proxy)}" if settings.is_demo(email) else email

    def current_user(request: Request) -> str | None:
        if not settings.auth:
            return "local@localhost"
        s = auth.unsign(request.cookies.get(auth.SESSION_COOKIE), settings.secret, "session")
        return s["email"] if s else None

    def require_user(request: Request) -> str:
        email = current_user(request)
        if not email:
            raise HTTPException(401, "login required")
        return email

    def require_json(request: Request) -> None:
        # Cross-site HTML forms cannot send application/json without a CORS preflight.
        if not request.headers.get("content-type", "").startswith("application/json"):
            raise HTTPException(415, "JSON required")

    def cookie(resp: Response, name: str, value: str, max_age: int) -> None:
        resp.set_cookie(name, value, max_age=max_age, httponly=True, samesite="lax", secure=settings.cookie_secure, path="/")

    @app.middleware("http")
    async def headers(request: Request, call_next):
        resp = await call_next(request)
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "same-origin"
        if request.url.path.startswith("/api/"):
            resp.headers.setdefault("Cache-Control", "no-store")
        return resp

    # ------------------------------------------------------------ auth

    @app.get("/api/health")
    def health():
        return {"ok": True}

    @app.post("/api/auth/start", dependencies=[Depends(require_json)])
    def start(body: StartBody, request: Request):
        raw = (body.email or "").strip().lower()
        demo = settings.is_demo(raw)  # test login: fixed code, no email (shared, so no per-address limit)
        email = raw if demo else auth.normalize_email(body.email, settings.allowed_domains)
        if not email:
            raise HTTPException(400, "Use your CUHK-SZ email (" + " or ".join("@" + d for d in settings.allowed_domains) + ").")
        ip = client_ip(request, settings.trust_proxy)
        if not ((demo or (throttle.allow(f"mail-min:{email}", 1, 60) and throttle.allow(f"mail-day:{email}", 8, 86400)))
                and throttle.allow(f"ip:{ip}", 30, 3600)):
            raise HTTPException(429, "Too many codes requested. Wait a minute and try again.")
        code, token = auth.new_challenge(settings.secret, email, settings.demo_code if demo else None)
        if not demo:
            try:
                send_code(settings, email, code, log=log)
            except Exception as e:  # noqa: BLE001 - report mail failures without leaking details
                log(f"mail error for {email}: {e!r}")
                raise HTTPException(502, "Could not send the email. Try again later.")
        resp = JSONResponse({"sent": not demo, "email": email, **({"demo": True} if demo else {})})
        cookie(resp, auth.CHALLENGE_COOKIE, token, auth.CODE_MINUTES * 60)
        return resp

    @app.post("/api/auth/verify", dependencies=[Depends(require_json)])
    def verify(body: VerifyBody, request: Request):
        ch = auth.unsign(request.cookies.get(auth.CHALLENGE_COOKIE), settings.secret, "challenge")
        if not ch:
            raise HTTPException(400, "The code expired. Ask for a new one.")
        if throttle.attempt(ch["nonce"]) > auth.MAX_ATTEMPTS:
            raise HTTPException(429, "Too many wrong codes. Ask for a new one.")
        code = "".join(ch_ for ch_ in body.code if ch_.isdigit())
        if auth.code_hash(settings.secret, ch["email"], ch["nonce"], code) != ch["h"]:
            raise HTTPException(400, "Wrong code.")
        resp = JSONResponse({"email": ch["email"]})
        cookie(resp, auth.SESSION_COOKIE, auth.new_session(settings.secret, ch["email"]), auth.SESSION_DAYS * 86400)
        resp.delete_cookie(auth.CHALLENGE_COOKIE, path="/")
        return resp

    @app.post("/api/auth/logout")
    def logout():
        resp = JSONResponse({"ok": True})
        resp.delete_cookie(auth.SESSION_COOKIE, path="/")
        return resp

    @app.get("/api/me")
    def me(request: Request, email: str = Depends(require_user)):
        return {"email": email, "auth": settings.auth, "advisor": llm is not None, "advisor_left": limits.left(quota_key(email, request)) if llm else 0,
                **({"demo": True} if settings.is_demo(email) else {})}

    # ------------------------------------------------------------ data (login required)

    @app.get("/api/catalog")
    def catalog_all(request: Request, _: str = Depends(require_user)):
        cat = get_catalog()
        if request.headers.get("if-none-match") == cat.etag:
            return Response(status_code=304)
        return Response(cat.compact_bytes, media_type="application/json",
                        headers={"ETag": cat.etag, "Cache-Control": "private, no-cache"})

    @app.get("/api/course/{code}")
    def course(code: str, _: str = Depends(require_user)):
        rec = get_catalog().course(code)
        if not rec:
            raise HTTPException(404, "no such course")
        return rec

    @app.get("/api/schemes")
    def schemes_index(_: str = Depends(require_user)):
        return {"schemes": [summary(s) for s in sorted(get_schemes().values(), key=lambda x: x["programme"])]}

    @app.get("/api/scheme/{sid}")
    def scheme(sid: str, _: str = Depends(require_user)):
        s = get_schemes().get(sid)
        if not s:
            raise HTTPException(404, "no such scheme")
        return s

    @app.get("/api/search")
    def search(request: Request, q: str = "", limit: int = 40, smart: bool = False, email: str = Depends(require_user)):
        q, limit = q[:200], max(1, min(limit, 200))
        if not smart or not q.strip():
            return {"q": q, "hits": [{"code": c, "score": sc} for c, sc in get_search().query(q, limit=limit)]}
        # Smart search: DeepSeek rewrites the words into keywords (EN + ZH); BM25 still does the ranking.
        key = " ".join(q.lower().split())
        expansion = rewrites.get(key)
        note = ""
        if expansion is None:
            if llm is None:
                note = "Smart search is not configured on this server; showing plain search."
            elif not search_limits.take(quota_key(email, request)):
                note = "You have used today's smart searches; showing plain search."
            else:
                try:
                    expansion = adv.expand_query(llm, q)
                    if len(rewrites) >= 500:
                        rewrites.pop(next(iter(rewrites)))
                    rewrites[key] = expansion
                except adv.LLMError as e:
                    log(f"smart search error: {e}")
                    note = "Smart search did not answer; showing plain search."
        if expansion is None:
            return {"q": q, "smart": False, "note": note,
                    "hits": [{"code": c, "score": sc} for c, sc in get_search().query(q, limit=limit)]}
        return {"q": q, "smart": True, "expansion": expansion,
                "hits": [{"code": c, "score": sc} for c, sc in adv.smart_rank(get_search(), q, expansion, limit=limit)]}

    @app.get("/api/insights")
    def insights_all(request: Request, _: str = Depends(require_user)):
        if "insights" not in state:
            body = json.dumps(insights.build(get_catalog().full), ensure_ascii=False, separators=(",", ":")).encode()
            state["insights"] = (body, hashlib.sha256(body).hexdigest()[:16])
        body, etag = state["insights"]
        if request.headers.get("if-none-match") == etag:
            return Response(status_code=304)
        return Response(body, media_type="application/json", headers={"ETag": etag, "Cache-Control": "private, no-cache"})

    @app.get("/api/timetable")
    def timetable_all(request: Request, _: str = Depends(require_user)):
        """Class times for the timetable page (one term; `sample` marks a past term used for testing)."""
        if "timetable" not in state:
            data = timetable.load(settings.root)
            body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode() if data else None
            state["timetable"] = (body, hashlib.sha256(body).hexdigest()[:16] if body else "")
        body, etag = state["timetable"]
        if body is None:
            raise HTTPException(404, "no class times yet")
        if request.headers.get("if-none-match") == etag:
            return Response(status_code=304)
        return Response(body, media_type="application/json", headers={"ETag": etag, "Cache-Control": "private, no-cache"})

    def advisor_call(email: str, body: AdvisorBody, fn):
        if llm is None:
            raise HTTPException(503, "The AI advisor is not configured on this server; the rule-based advisor still works.")
        if not limits.take(email):
            raise HTTPException(429, "You have used today's AI advisor requests. The rule-based advisor still works.")
        ctx = adv.clean_context(body.context)
        cands = adv.clean_candidates(body.candidates)
        if not cands:
            raise HTTPException(400, "No candidate courses sent.")
        try:
            out = fn(ctx, cands)
        except adv.LLMError as e:
            log(f"advisor error: {e}")
            raise HTTPException(502, "The AI advisor did not answer. Try again in a moment.")
        out["left"] = limits.left(email)
        return out

    @app.post("/api/advisor/refine", dependencies=[Depends(require_json)])
    def advisor_refine(body: AdvisorBody, request: Request, email: str = Depends(require_user)):
        return advisor_call(quota_key(email, request), body, lambda ctx, cands: adv.refine(llm, ctx, cands, get_catalog()))

    @app.post("/api/advisor/chat", dependencies=[Depends(require_json)])
    def advisor_chat(body: AdvisorBody, request: Request, email: str = Depends(require_user)):
        if not body.messages:
            raise HTTPException(400, "No message.")
        return advisor_call(quota_key(email, request), body, lambda ctx, cands: adv.chat(llm, body.messages, ctx, cands, get_catalog(), get_search()))

    @app.get("/api/ai")
    def ai_data(_: str = Depends(require_user)):
        """The AI-major data the explorer/planner were built on (scheme, profiles, edges)."""
        path = app_dir / "data.json"
        if not path.exists():
            from cuhksz_courses.export import write
            write(settings.root)
        if not settings.auth:  # local use: your own enrolment and materials stay in
            return Response(path.read_bytes(), media_type="application/json")
        if "public" not in state:
            state["public"] = public_ai_data(json.loads(path.read_text(encoding="utf-8")))
        return state["public"]

    # ------------------------------------------------------------ pages

    @app.get("/")
    def index(request: Request):
        if not current_user(request):
            # Visitors (and link-preview crawlers) get the public welcome page, not a bare sign-in form.
            welcome = app_dir / "welcome.html"
            if welcome.is_file():
                return FileResponse(welcome, headers={"Cache-Control": "no-cache"})
            return RedirectResponse("/login.html", status_code=303)
        return FileResponse(app_dir / "index.html", headers={"Cache-Control": "no-cache"})

    @app.get("/{path:path}")
    def static(path: str, request: Request):
        target = (app_dir / path).resolve()
        if app_dir.resolve() not in target.parents or not target.is_file() or target.name in NEVER_SERVE or target.name.endswith(".test.js"):
            raise HTTPException(404)
        if target.name in PUBLIC_PAGES:
            return FileResponse(target, headers={"Cache-Control": "no-cache"})
        if target.suffix in STATIC_TYPES:
            return FileResponse(target, headers={"Cache-Control": "no-cache"})
        if target.suffix == ".html" and current_user(request):
            return FileResponse(target, headers={"Cache-Control": "no-cache"})
        raise HTTPException(404)

    return app


def public_ai_data(data: dict) -> dict:
    """data.json without the owner's personal parts: Blackboard enrolment and material file lists."""
    out = {k: v for k, v in data.items() if k != "enrolled"}
    out["enrolled"] = []
    out["courses"] = {code: {**c, "materials": []} for code, c in data["courses"].items()}
    return out


def client_ip(request: Request, trust_proxy: bool) -> str:
    """The caller's IP. Behind a hosting proxy every request comes from the proxy, so take the
    first X-Forwarded-For hop instead (only when told to: the header is client-controlled otherwise)."""
    if trust_proxy:
        fwd = request.headers.get("x-forwarded-for", "")
        if fwd.strip():
            return fwd.split(",")[0].strip()
    return request.client.host if request.client else "?"


def is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def run(root: Path, host: str = "127.0.0.1", port: int = 8000) -> int:
    import uvicorn

    settings = Settings.from_env(root)
    local = is_loopback(host)
    if not settings.auth and not local:
        raise SystemExit("COURSES_AUTH=off is only allowed on 127.0.0.1")
    if local and "COURSES_COOKIE_SECURE" not in os.environ:
        settings.cookie_secure = False  # plain http on localhost
    if not local and settings.secret_was_generated:
        raise SystemExit("set COURSES_SECRET before serving publicly")
    if not local and settings.mail == "console":
        print("warning: COURSES_MAIL=console on a public host: codes only appear in the server log")
    app = create_app(settings)
    if not local:
        keepalive.start(log=_log)
    print(f"Serving http://{host}:{port}/  (login {'on, mail=' + settings.mail if settings.auth else 'off'})", flush=True)
    uvicorn.run(app, host=host, port=port, log_level="warning")
    return 0
