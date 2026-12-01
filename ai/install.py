"""Install optional Windows AI dependencies and the pinned model bundle."""

from importlib.util import find_spec
from pathlib import Path
import shutil
import subprocess
import sys

from models.assistant_assets import prepare, ready
from models.sources import ROOT


MODULES = ("faster_whisper", "cv2", "piper", "sounddevice")


def available() -> bool:
    return all(find_spec(name) is not None for name in MODULES) and ready()


def install() -> None:
    installed = ROOT / ".runtime" / "tools"
    uv = shutil.which("uv.exe") or installed / "bin" / "uv.exe"
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    if not Path(uv).is_file():
        launcher = shutil.which("py.exe")
        if not launcher:
            raise RuntimeError("Per installare l'assistente serve uv o il Python Launcher di Windows.")
        subprocess.run([launcher, "-m", "pip", "install", "--target", str(installed), "uv==0.13.10"],
                       check=True, creationflags=flags)
    subprocess.run([str(uv), "pip", "install", "--python", sys.executable, "-r",
                    str(ROOT / "requirements-ai-win.lock.txt")], check=True, creationflags=flags)
    prepare()


if __name__ == "__main__":
    install()
