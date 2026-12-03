"""First-time setup of the laptop server. Run it with setup-server.bat (safe to run again).

1. Creates the Python environment in backend/.venv and installs the backend packages.
2. Creates .env from .env.example if missing, with a random JWT_SECRET and DEMO_PASSWORD.
3. Downloads the tunnel programs (cloudflared, ngrok) into tools/bin from their official sites
   and checks their digital signatures.
"""
from __future__ import annotations

import io
import secrets
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENV = ROOT / "backend" / ".venv"
VPY = VENV / "Scripts" / "python.exe"
BIN = ROOT / "tools" / "bin"
DOWNLOADS = {
    "cloudflared.exe": ("https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe",
                        "Cloudflare, Inc."),
    "ngrok.exe": ("https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-windows-amd64.zip", "ngrok, Inc."),
}


def step(msg: str) -> None:
    print(f"\n=== {msg}", flush=True)


def make_venv() -> None:
    step("Python environment")
    if not VPY.exists():
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
    subprocess.run([str(VPY), "-m", "pip", "install", "--upgrade", "pip", "-q"], check=False)
    subprocess.run([str(VPY), "-m", "pip", "install", "-q", "-r", str(ROOT / "backend" / "requirements.txt"), "anthropic"],
                   check=True)
    print("Backend packages installed.")


def make_env() -> None:
    step("Settings file (.env)")
    env, example = ROOT / ".env", ROOT / ".env.example"
    if not env.exists():
        shutil.copy(example, env)
        print("Created .env from .env.example.")
    lines = env.read_text(encoding="utf-8").splitlines()
    out, changed = [], False
    for ln in lines:
        key, _, val = ln.partition("=")
        val = val.split("#", 1)[0].strip()
        if key == "JWT_SECRET" and (not val or val.startswith("change-me")):
            ln, changed = f"JWT_SECRET={secrets.token_urlsafe(48)}", True
        elif key == "DEMO_PASSWORD" and not val:
            pw = "Neo-" + "".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(10))
            ln, changed = f"DEMO_PASSWORD={pw}", True
        out.append(ln)
    if changed:
        env.write_text("\n".join(out) + "\n", encoding="utf-8")
        print("Generated a random JWT_SECRET and DEMO_PASSWORD.")
    missing = [k for k in ("HIVEMQ_HOST", "HIVEMQ_USERNAME", "HIVEMQ_PASSWORD")
               if not any(l.startswith(k + "=") and l.split("=", 1)[1].strip()
                          and "your-cluster" not in l for l in out)]
    if missing:
        print("STILL TO DO: open .env in Notepad and fill in " + ", ".join(missing) + ".")


def signed_by(path: Path, company: str) -> bool:
    ps = f"(Get-AuthenticodeSignature '{path}').SignerCertificate.Subject; (Get-AuthenticodeSignature '{path}').Status"
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    return company in r.stdout and "Valid" in r.stdout


def download_tools() -> None:
    step("Tunnel programs")
    BIN.mkdir(parents=True, exist_ok=True)
    for name, (url, company) in DOWNLOADS.items():
        target = BIN / name
        if target.exists():
            print(f"{name}: already there.")
            continue
        print(f"Downloading {name} ...", flush=True)
        data = urllib.request.urlopen(url, timeout=600).read()
        if url.endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                data = z.read(name)
        tmp = target.with_suffix(".tmp.exe")
        tmp.write_bytes(data)
        if not signed_by(tmp, company):
            tmp.unlink()
            print(f"{name}: signature check FAILED, file deleted. Download it yourself from the official site.")
            continue
        tmp.replace(target)
        print(f"{name}: downloaded and signature verified ({company}).")


def main() -> int:
    make_venv()
    make_env()
    try:
        download_tools()
    except OSError as e:
        print(f"Download failed ({e}). Check the internet connection and run setup-server.bat again.")
    step("Done")
    print("Next: fill in .env if asked above, then double-click start-server.bat.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
