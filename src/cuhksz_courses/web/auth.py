"""Campus-email login with stateless signed tokens (no database).

Flow: /api/auth/start emails a 6-digit code and sets a signed *challenge*
cookie; /api/auth/verify checks the code against it and sets a signed
*session* cookie. Only the code's hash is in the challenge, so the cookie
alone does not reveal the code.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from collections import defaultdict, deque

SESSION_COOKIE = "cx_session"
CHALLENGE_COOKIE = "cx_challenge"
SESSION_DAYS = 30
CODE_MINUTES = 10
MAX_ATTEMPTS = 5

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)$")


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def sign(payload: dict, secret: str, purpose: str) -> str:
    body = _b64(json.dumps(payload, separators=(",", ":")).encode())
    mac = hmac.new(secret.encode(), f"{purpose}.{body}".encode(), hashlib.sha256).digest()
    return f"{body}.{_b64(mac)}"


def unsign(token: str | None, secret: str, purpose: str) -> dict | None:
    """The payload, or None if the token is missing, forged or expired."""
    if not token or token.count(".") != 1:
        return None
    body, mac = token.split(".")
    want = hmac.new(secret.encode(), f"{purpose}.{body}".encode(), hashlib.sha256).digest()
    try:
        if not hmac.compare_digest(want, _unb64(mac)):
            return None
        payload = json.loads(_unb64(body))
    except (ValueError, json.JSONDecodeError):
        return None
    if payload.get("exp", 0) < time.time():
        return None
    return payload


def normalize_email(email: str, allowed: tuple[str, ...]) -> str | None:
    """Lower-cased address if it belongs to an allowed domain, else None."""
    email = (email or "").strip().lower()
    m = EMAIL_RE.match(email)
    if not m or len(email) > 254:
        return None
    return email if m.group(1) in allowed else None


def code_hash(secret: str, email: str, nonce: str, code: str) -> str:
    return hmac.new(secret.encode(), f"{email}|{nonce}|{code}".encode(), hashlib.sha256).hexdigest()


def new_challenge(secret: str, email: str, code: str | None = None) -> tuple[str, str]:
    """(code to email, challenge token for the cookie); `code` fixes it (the test login)"""
    code = code or f"{secrets.randbelow(10**6):06d}"
    nonce = secrets.token_urlsafe(12)
    token = sign({"email": email, "nonce": nonce, "h": code_hash(secret, email, nonce, code),
                  "exp": int(time.time()) + CODE_MINUTES * 60}, secret, "challenge")
    return code, token


def new_session(secret: str, email: str) -> str:
    return sign({"email": email, "exp": int(time.time()) + SESSION_DAYS * 86400}, secret, "session")


class Throttle:
    """In-memory sliding-window limits. Reset on restart, which is acceptable here."""

    def __init__(self):
        self.events: dict[str, deque] = defaultdict(deque)
        self.attempts: dict[str, int] = defaultdict(int)

    def allow(self, key: str, limit: int, seconds: int, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        q = self.events[key]
        while q and q[0] <= now - seconds:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True

    def attempt(self, nonce: str) -> int:
        self.attempts[nonce] += 1
        if len(self.attempts) > 50_000:  # bounded memory
            self.attempts.clear()
        return self.attempts[nonce]
