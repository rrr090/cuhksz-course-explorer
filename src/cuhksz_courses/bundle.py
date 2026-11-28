"""Build deploy/: everything the website needs and nothing else.

    cuhksz-courses bundle        -> deploy/ (git-ignored here)

The folder is a self-contained project: code, the static app, the newest SIS
snapshot (catalogue + requirements only), the study schemes, and a Dockerfile.
`app/data.json` is written without the owner's Blackboard enrolment and
material lists. The SIS snapshot is university-internal, so the folder may
only go to a private repository or registry.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from cuhksz_courses.sis_reqs import latest_dir

APP_SKIP = {"data.json", "package.json"}

DOCKERFILE = """FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 COURSES_ROOT=/srv COURSES_TRUST_PROXY=1 PORT=8000
WORKDIR /srv
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir . && useradd --create-home web
COPY app ./app
COPY data ./data
USER web
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request,os; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\\"PORT\\"]}/api/health')"
CMD ["sh", "-c", "exec cuhksz-courses web --host 0.0.0.0 --port ${PORT}"]
"""

DOCKERIGNORE = """.env
.git
**/__pycache__
"""

GITIGNORE = """.env
__pycache__/
"""

DEPLOY_MD = """# Deploying the CUHK-SZ Course Explorer

This folder was made by `cuhksz-courses bundle`. It holds SIS course data, which is
university-internal: keep the repository / image **private**.

## Environment variables

| Variable | Needed | What |
|---|---|---|
| `COURSES_SECRET` | yes | long random string; signs login codes and sessions (`python -c "import secrets; print(secrets.token_urlsafe(48))"`) |
| `COURSES_MAIL` | yes | `brevo` (HTTP API, works on hosts that block SMTP) or `smtp` |
| `COURSES_MAIL_FROM` | yes | sender address verified at the mail provider |
| `BREVO_API_KEY` | with brevo | Brevo API key |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` | with smtp | SMTP login |
| `DEEPSEEK_API_KEY` | optional | turns on the AI review and AI chat; without it the rule-based advisor still works |
| `DEEPSEEK_MODEL`, `DEEPSEEK_BASE_URL` | optional | default `deepseek-chat`, `https://api.deepseek.com` |
| `COURSES_ADVISOR_PER_USER_DAY`, `COURSES_ADVISOR_GLOBAL_DAY` | optional | AI call caps (30 / 2000) |
| `COURSES_ALLOWED_DOMAINS` | optional | default `link.cuhk.edu.cn,cuhk.edu.cn` |

The Dockerfile already sets `COURSES_TRUST_PROXY=1` (client IP from the host's proxy) and
listens on `$PORT`.

## Render (free web service)

1. Push this folder to a **private** GitHub repository.
2. Render → New → Web Service → that repository. Runtime: Docker. Instance: Free.
3. Add the environment variables above. Health check path: `/api/health`.
4. Deploy. The free tier sleeps after ~15 minutes idle; the first visit after that takes 30-60 s.

## Koyeb (free instance)

Same idea: New App → GitHub (private repo) → Dockerfile builder → port 8000 → env vars.

## After the first deploy

- Log in with your own `@link.cuhk.edu.cn` address. If the code lands in Junk, mark it
  "not junk"; a new sender often starts there.
- New SIS snapshot or schemes: rerun `cuhksz-courses bundle` in the main project, copy the
  folder over this repository, commit, push. The host redeploys.
"""


def _copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def build(root: Path, out: Path) -> Path:
    root, out = Path(root), Path(out)
    if out.resolve() == root.resolve() or root.resolve() in out.resolve().parents and out.name in {"app", "data", "src"}:
        raise SystemExit(f"refusing to build into {out}")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    for f in (root / "src" / "cuhksz_courses").rglob("*.py"):
        _copy(f, out / f.relative_to(root))
    _copy(root / "pyproject.toml", out / "pyproject.toml")

    app = root / "app"
    for f in app.rglob("*"):
        if f.is_file() and f.name not in APP_SKIP and not f.name.endswith(".test.js"):
            _copy(f, out / f.relative_to(root))
    data_json = app / "data.json"
    if not data_json.exists():
        from cuhksz_courses.export import write
        write(root)
    from cuhksz_courses.web.server import public_ai_data
    public = public_ai_data(json.loads(data_json.read_text(encoding="utf-8")))
    (out / "app" / "data.json").write_text(json.dumps(public, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    snap = latest_dir(root)
    for name in ("catalog.json", "requirements.json"):
        if (snap / name).exists():
            _copy(snap / name, out / "data" / "sis" / snap.name / name)
    _copy(root / "data" / "scheme.json", out / "data" / "scheme.json")
    for f in (root / "data" / "schemes").glob("*.json"):
        _copy(f, out / "data" / "schemes" / f.name)

    (out / "Dockerfile").write_text(DOCKERFILE, encoding="utf-8")
    (out / ".dockerignore").write_text(DOCKERIGNORE, encoding="utf-8")
    (out / ".gitignore").write_text(GITIGNORE, encoding="utf-8")
    (out / "DEPLOY.md").write_text(DEPLOY_MD, encoding="utf-8")
    return out
