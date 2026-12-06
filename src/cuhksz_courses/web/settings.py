"""Server settings from environment variables (and an optional, git-ignored .env file)."""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path


def load_dotenv(path: Path) -> None:
    """KEY=value lines; real environment variables win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _flag(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    return default if v is None else v.strip().lower() in ("1", "true", "yes", "on")


@dataclass
class Settings:
    root: Path
    secret: str = ""
    auth: bool = True                     # COURSES_AUTH=off only for local use on 127.0.0.1
    allowed_domains: tuple[str, ...] = ("link.cuhk.edu.cn", "cuhk.edu.cn")
    cookie_secure: bool = True            # needs https; off for local http
    mail: str = "console"                 # console | smtp | brevo
    mail_from: str = ""
    smtp: dict = field(default_factory=dict)
    brevo_key: str = ""
    deepseek_key: str = ""
    deepseek_model: str = "deepseek-flash"
    deepseek_url: str = "https://api.deepseek.com"
    advisor_per_user_day: int = 30
    advisor_global_day: int = 2000
    trust_proxy: bool = False             # behind Render/Koyeb: client IP from X-Forwarded-For
    # Test login (for judges and testers): this address signs in with a fixed 6-digit code and
    # no email is sent. Off unless COURSES_DEMO_CODE is set; keep the code out of public repos.
    demo_email: str = "000000000@link.cuhk.edu.cn"
    demo_code: str = ""
    secret_was_generated: bool = False

    def is_demo(self, email: str) -> bool:
        return bool(self.demo_code) and email == self.demo_email

    @classmethod
    def from_env(cls, root: Path) -> "Settings":
        load_dotenv(root / ".env")
        env = os.environ.get
        secret = env("COURSES_SECRET", "")
        generated = not secret
        demo_code = "".join(ch for ch in env("COURSES_DEMO_CODE", "") if ch.isdigit())
        return cls(
            root=root,
            secret=secret or secrets.token_urlsafe(32),
            secret_was_generated=generated,
            auth=_flag("COURSES_AUTH", True),
            allowed_domains=tuple(d.strip().lower() for d in env("COURSES_ALLOWED_DOMAINS", "link.cuhk.edu.cn,cuhk.edu.cn").split(",") if d.strip()),
            cookie_secure=_flag("COURSES_COOKIE_SECURE", True),
            mail=env("COURSES_MAIL", "console").lower(),
            mail_from=env("COURSES_MAIL_FROM", ""),
            smtp={"host": env("SMTP_HOST", ""), "port": int(env("SMTP_PORT", "465")),
                  "user": env("SMTP_USER", ""), "password": env("SMTP_PASSWORD", "")},
            brevo_key=env("BREVO_API_KEY", ""),
            deepseek_key=env("DEEPSEEK_API_KEY", ""),
            deepseek_model=env("DEEPSEEK_MODEL", "deepseek-flash"),
            deepseek_url=env("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            advisor_per_user_day=int(env("COURSES_ADVISOR_PER_USER_DAY", "30")),
            advisor_global_day=int(env("COURSES_ADVISOR_GLOBAL_DAY", "2000")),
            trust_proxy=_flag("COURSES_TRUST_PROXY", False),
            demo_email=env("COURSES_DEMO_EMAIL", "000000000@link.cuhk.edu.cn").strip().lower(),
            demo_code=demo_code if len(demo_code) == 6 else "",
        )
