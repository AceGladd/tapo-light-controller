import hashlib
import importlib.util
import os
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = (
    Path(os.environ.get("LOCALAPPDATA", Path.home()))
    / "TapoLightStudio"
    / f"runtime-{sys.version_info.major}.{sys.version_info.minor}"
)
PYTHON = ENV / "Scripts" / "python.exe"


def prepare():
    if sys.version_info < (3, 10):
        raise RuntimeError("Python 3.10 veya daha yeni bir sürüm gerekli.")
    if importlib.util.find_spec("tkinter") is None:
        raise RuntimeError("Python kurulumunda Tcl/Tk bileşenini etkinleştirin.")
    if not PYTHON.is_file():
        print("Yerel Python ortami hazirlaniyor...", flush=True)
        venv.EnvBuilder(with_pip=True).create(ENV)
    requirements = ROOT / "requirements.txt"
    fingerprint = hashlib.sha256(requirements.read_bytes()).hexdigest()
    stamp = ENV / "studio-requirements"
    if not stamp.exists() or stamp.read_text() != fingerprint:
        subprocess.run([str(PYTHON), "-m", "pip", "install", "-r", str(requirements)], check=True)
        stamp.write_text(fingerprint)


def main():
    prepare()
    subprocess.Popen([str(PYTHON.with_name("pythonw.exe")), "-B", str(ROOT / "app.py")], cwd=ROOT)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"Başlatma başarısız. {exc}", file=sys.stderr)
        raise SystemExit(1)
