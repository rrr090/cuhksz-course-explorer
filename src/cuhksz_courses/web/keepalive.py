"""Keep a free Render service awake by pinging its own public URL.

Render's free plan puts a web service to sleep after 15 minutes without
inbound traffic. A request the service sends to its own public address goes
out through Render's edge and back in, so it counts as inbound traffic. This
replaces the external cron-job.org ping, which stopped working.

It runs only when the public URL is known: COURSES_KEEPALIVE_URL, or
RENDER_EXTERNAL_URL, which Render sets on every web service. Set
COURSES_KEEPALIVE=off to disable it.
"""

from __future__ import annotations

import os
import threading
import urllib.request

INTERVAL = 10 * 60  # seconds; Render sleeps after 15 idle minutes


def target_url(env=os.environ) -> str | None:
    if env.get("COURSES_KEEPALIVE", "").lower() in {"0", "off", "false", "no"}:
        return None
    base = env.get("COURSES_KEEPALIVE_URL") or env.get("RENDER_EXTERNAL_URL")
    if not base or not base.startswith("https://"):
        return None
    return base.rstrip("/") + "/api/health"


def ping(url: str, log=print, timeout: float = 30) -> bool:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "course-explorer-keepalive"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200
    except Exception as exc:  # noqa: BLE001 - a failed ping must never stop the loop
        log(f"keep-alive ping failed: {exc}")
        return False


def start(log=print, interval: float = INTERVAL, env=os.environ) -> threading.Thread | None:
    url = target_url(env)
    if not url:
        return None
    stop = threading.Event()

    def loop():
        while not stop.wait(interval):
            ping(url, log)

    thread = threading.Thread(target=loop, name="keepalive", daemon=True)
    thread.stop = stop  # type: ignore[attr-defined]
    thread.start()
    log(f"keep-alive: pinging {url} every {int(interval)} s")
    return thread
