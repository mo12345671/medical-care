"""Start the backend and a free public Cloudflare tunnel, then show the address to type into the app.

Run it with start-server.bat. Keep the window open; closing it stops the server and the tunnel.
"""
from __future__ import annotations

import ctypes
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
CLOUDFLARED = ROOT / "tools" / "bin" / "cloudflared.exe"
URL_FILE = ROOT / "server-url.txt"
PORT = 8000
URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")


def port_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def keep_awake() -> None:
    """Stop Windows from sleeping while this window is open (the lid must stay open)."""
    if sys.platform == "win32":
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)


def wait_healthy(timeout: float = 60) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=3) as r:
                if r.status == 200:
                    return True
        except OSError:
            time.sleep(1)
    return False


def banner(url: str) -> None:
    line = "=" * 70
    print(f"\n{line}\n  SERVER ADDRESS FOR THE APP (also copied to the clipboard):\n\n      {url}\n")
    print("  In the app: sign-in screen -> Real monitor -> paste this address.")
    print("  Demo account: demo@example.com / demo-password-123")
    print("  Pico config.py: DEVICE_ID = \"device01\"  (linked to the first demo baby)")
    print(f"\n  Keep this window open and the laptop lid open. Close it to stop.\n{line}\n", flush=True)


def main() -> int:
    keep_awake()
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
    if not wait_healthy():
        print("Backend did not start. Check the messages above.")
        return 1
    print("Backend is running.")

    if not CLOUDFLARED.exists():
        print(f"Tunnel program missing: {CLOUDFLARED}\nDownload cloudflared-windows-amd64.exe from "
              "https://github.com/cloudflare/cloudflared/releases and save it there as cloudflared.exe.")
        return 1

    print("Opening public tunnel (can take up to a minute)...")
    tunnel = subprocess.Popen([str(CLOUDFLARED), "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{PORT}"],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    procs.append(tunnel)

    found = threading.Event()

    def read_tunnel() -> None:
        assert tunnel.stdout
        for line in tunnel.stdout:
            m = URL_RE.search(line)
            if m and not found.is_set():
                url = m.group(0)
                URL_FILE.write_text(url + "\n", encoding="utf-8")
                try:
                    subprocess.run("clip", input=url, text=True, check=False)
                except OSError:
                    pass
                found.set()
                banner(url)
            elif "ERR" in line and "Retrying" not in line:
                print("tunnel:", line.strip(), flush=True)

    threading.Thread(target=read_tunnel, daemon=True).start()
    try:
        while True:
            if tunnel.poll() is not None:
                print("Tunnel stopped. Run start-server.bat again (the address will change).")
                return 1
            time.sleep(2)
    except KeyboardInterrupt:
        print("Stopping...")
        return 0
    finally:
        for p in procs:
            p.terminate()


if __name__ == "__main__":
    sys.exit(main())
