#!/usr/bin/env python3
"""RemoteLab watcher v5.

Local only. Never kills python.exe / api_server.
Never kills a healthy cloudflared.
If :8080 is up and cloudflared is gone → start tunnel (http2) and write URL.
"""
from __future__ import annotations

import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"C:\Users\georg\Desktop\RemoteLab")
WORK = Path(r"C:\RemoteLab_work")
SERVER = ROOT / "server"
TOKEN = "9437"
LOCAL = "http://127.0.0.1:8080"
CF_LOG = WORK / "cloudflared.log"
LOG = WORK / "watcher.log"
URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com", re.I)
CHECK = 20
COOLDOWN = 90

WORK.mkdir(parents=True, exist_ok=True)


def log(msg: str) -> None:
    line = f"{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')} {msg}"
    print(line, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def write_url(url: str) -> None:
    url = url.rstrip("/")
    for p in (WORK / "tunnel_url.txt", ROOT / "tunnel_url.txt"):
        try:
            p.write_text(url + "\n", encoding="utf-8")
        except OSError:
            pass


def local_ok() -> bool:
    try:
        import urllib.request
        req = urllib.request.Request(f"{LOCAL}/?token={TOKEN}")
        with urllib.request.urlopen(req, timeout=4) as r:
            return r.status < 500
    except Exception:
        return False


def cf_running() -> bool:
    try:
        r = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq cloudflared.exe"],
            capture_output=True, text=True, timeout=15,
        )
        return "cloudflared.exe" in (r.stdout or "")
    except Exception:
        return False


def harvest_url() -> str | None:
    found = []
    for p in (CF_LOG, WORK / "tunnel_url.txt", SERVER / "server.log"):
        if not p.exists():
            continue
        try:
            found.extend(URL_RE.findall(p.read_text(encoding="utf-8", errors="replace")[-80_000:]))
        except OSError:
            pass
    return found[-1] if found else None


def start_cloudflared() -> None:
    exe = SERVER / "cloudflared.exe"
    if not exe.exists():
        log("cloudflared.exe missing")
        return
    logf = open(CF_LOG, "ab")
    flags = 0
    if sys.platform == "win32":
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    subprocess.Popen(
        [str(exe), "tunnel", "--url", "http://127.0.0.1:8080",
         "--protocol", "http2", "--no-autoupdate"],
        cwd=str(SERVER),
        stdout=logf,
        stderr=subprocess.STDOUT,
        creationflags=flags,
    )
    log("started cloudflared http2")


def loop() -> None:
    log("watcher v5 start")
    last = 0.0
    last_url = ""
    miss = 0
    while True:
        ok = local_ok()
        cf = cf_running()
        url = harvest_url()
        if url and url != last_url:
            write_url(url)
            log(f"url {url}")
            last_url = url
        if ok:
            miss = 0
            if not cf:
                now = time.time()
                if now - last >= COOLDOWN:
                    last = now
                    log("8080 up, cloudflared down → start tunnel only")
                    start_cloudflared()
        else:
            miss += 1
            log(f"8080 down miss={miss} cf={cf}")
        time.sleep(CHECK)


if __name__ == "__main__":
    try:
        loop()
    except KeyboardInterrupt:
        sys.exit(0)
