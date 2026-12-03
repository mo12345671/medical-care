"""Start the backend and a public tunnel so the phone app can reach it from any network.

Run it with start-server.bat. Keep the window open; closing it stops the server and the tunnel.

- With NGROK_AUTHTOKEN and NGROK_DOMAIN in .env: ngrok gives the SAME address every time, and the APK
  has that address built in, so the app works as soon as this window shows "READY".
- Without them: a free Cloudflare tunnel with a NEW address each time; type it into the app.
"""
from __future__ import annotations

import ctypes
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
PY = BACKEND / ".venv" / "Scripts" / "python.exe"
BIN = ROOT / "tools" / "bin"
CLOUDFLARED = BIN / "cloudflared.exe"
NGROK = BIN / "ngrok.exe"
URL_FILE = ROOT / "server-url.txt"
PORT = 8000
CF_URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")


def read_env() -> dict[str, str]:
    env: dict[str, str] = {}
    try:
        for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    except OSError:
        pass
    return env


def port_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def keep_awake() -> None:
    """Stop Windows from sleeping while this window is open (the lid must stay open)."""
    if sys.platform == "win32":
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)


def healthy(url: str, timeout: float = 5) -> bool:
    try:
        req = urllib.request.Request(f"{url}/health", headers={"ngrok-skip-browser-warning": "1"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status == 200
    except OSError:
        return False


def wait_until(check, timeout: float) -> bool:  # type: ignore[no-untyped-def]
    end = time.time() + timeout
    while time.time() < end:
        if check():
            return True
        time.sleep(2)
    return False


def banner(url: str, fixed: bool, password: str) -> None:
    line = "=" * 70
    print(f"\n{line}\n  READY. Server address:  {url}")
    if fixed:
        print("  This address never changes; the app already knows it. Just open the app.")
    else:
        print("  (copied to the clipboard) In the app: sign-in -> Real monitor -> paste it.")
        print("  Tip: add NGROK_AUTHTOKEN and NGROK_DOMAIN to .env for a fixed address.")
    print(f"  App sign-in:  demo@example.com  /  {password or '(DEMO_PASSWORD in .env)'}")
    print("  Pico config.py: DEVICE_ID = \"device01\"  (shown as \"Baby Normal\")")
    print(f"\n  Keep this window open and the laptop lid open. Close it to stop.\n{line}\n", flush=True)


def start_ngrok(env: dict[str, str]) -> tuple[subprocess.Popen, str] | None:
    token, domain = env.get("NGROK_AUTHTOKEN", ""), env.get("NGROK_DOMAIN", "")
    if not (token and domain):
        return None
    if not NGROK.exists():
        print(f"ngrok settings found in .env but {NGROK} is missing; using Cloudflare instead.")
        return None
    domain = re.sub(r"^https?://", "", domain).strip("/")
    url = f"https://{domain}"
    print(f"Opening fixed address {url} ...")
    proc = subprocess.Popen([str(NGROK), "http", f"--url={url}", "--log=stdout", "--log-level=warn", str(PORT)],
                            env={**os.environ, "NGROK_AUTHTOKEN": token},   # token never on the command line
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")

    def echo() -> None:
        assert proc.stdout
        for ln in proc.stdout:
            if "lvl=eror" in ln or "ERR_NGROK" in ln or "err=" in ln:
                print("ngrok:", ln.strip(), flush=True)
    threading.Thread(target=echo, daemon=True).start()
    if not wait_until(lambda: healthy(url) or proc.poll() is not None, 60) or proc.poll() is not None:
        print("ngrok did not start (check NGROK_AUTHTOKEN and NGROK_DOMAIN in .env). Using Cloudflare instead.")
        proc.terminate()
        return None
    return proc, url


def start_cloudflare() -> tuple[subprocess.Popen, str] | None:
    if not CLOUDFLARED.exists():
        print(f"Tunnel program missing: {CLOUDFLARED}")
        return None
    print("Opening a temporary Cloudflare address (up to a minute)...")
    proc = subprocess.Popen([str(CLOUDFLARED), "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{PORT}"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    found: list[str] = []

    def read() -> None:
        assert proc.stdout
        for ln in proc.stdout:
            m = CF_URL_RE.search(ln)
            if m and not found:
                found.append(m.group(0))
    threading.Thread(target=read, daemon=True).start()
    if not wait_until(lambda: bool(found) or proc.poll() is not None, 90) or not found:
        proc.terminate()
        return None
    url = found[0]
    try:
        subprocess.run("clip", input=url, text=True, check=False)
    except OSError:
        pass
    wait_until(lambda: healthy(url, 10), 60)      # new addresses take a few seconds to work
    return proc, url


def main() -> int:
    keep_awake()
    env = read_env()
    procs: list[subprocess.Popen] = []

    if port_open(PORT):
        print(f"Backend already running on port {PORT}, using it.")
    else:
        if not PY.exists():
            print(f"Python environment not found at {PY}. See README section 4.")
            return 1
        print("Starting backend...")
        procs.append(subprocess.Popen([str(PY), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
                                      cwd=BACKEND))
    if not wait_until(lambda: healthy(f"http://127.0.0.1:{PORT}"), 90):
        print("Backend did not start. Check the messages above.")
        return 1
    print("Backend is running.")

    tunnel = start_ngrok(env)
    fixed = tunnel is not None
    if tunnel is None:
        tunnel = start_cloudflare()
    if tunnel is None:
        print("Could not open a public address. The app works only on this Wi-Fi.")
        return 1
    proc, url = tunnel
    procs.append(proc)
    URL_FILE.write_text(url + "\n", encoding="utf-8")
    banner(url, fixed, env.get("DEMO_PASSWORD", ""))

    try:
        while proc.poll() is None:
            time.sleep(2)
        print("Tunnel stopped. Run start-server.bat again.")
        return 1
    except KeyboardInterrupt:
        print("Stopping...")
        return 0
    finally:
        for p in procs:
            p.terminate()


if __name__ == "__main__":
    sys.exit(main())
