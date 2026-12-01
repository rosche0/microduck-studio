"""Start the Windows desktop and surface errors normally hidden by pythonw."""

from contextlib import redirect_stderr, redirect_stdout
from ctypes import windll
from datetime import datetime
from pathlib import Path
import traceback


def main() -> int:
    logfile = Path(__file__).resolve().parents[1] / "runs" / "startup" / "studio.log"
    try:
        logfile.parent.mkdir(parents=True, exist_ok=True)
        with logfile.open("a", encoding="utf-8", buffering=1) as log, redirect_stdout(log), redirect_stderr(log):
            print(f"\nAvvio Studio {datetime.now().astimezone().isoformat(timespec='seconds')}")
            try:
                from desktop.main import main as start_studio

                return start_studio()
            except Exception:
                traceback.print_exc(file=log)
                raise
    except Exception as exc:
        windll.user32.MessageBoxW(None, f"{exc}\n\nDettagli in {logfile}", "Microduck Studio", 0x10)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
