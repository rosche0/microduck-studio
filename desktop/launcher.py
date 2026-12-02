"""Start the Windows desktop and surface errors normally hidden by pythonw."""

from contextlib import redirect_stderr, redirect_stdout
from ctypes import windll
from datetime import datetime
import faulthandler
import traceback

from models.paths import RUNS


def main() -> int:
    logfile = RUNS / "startup" / "studio.log"
    try:
        logfile.parent.mkdir(parents=True, exist_ok=True)
        if logfile.is_file() and logfile.stat().st_size >= 2 * 1024**2:
            try:
                logfile.replace(logfile.with_suffix(".precedente.log"))
            except OSError:
                pass  # Another invocation can already have an open log on Windows.
        with logfile.open("a", encoding="utf-8", buffering=1) as log, redirect_stdout(log), redirect_stderr(log):
            faulthandler.enable(file=log)
            print(f"\nAvvio Studio {datetime.now().astimezone().isoformat(timespec='seconds')}")
            try:
                from desktop.main import main as start_studio

                return start_studio()
            except Exception:
                traceback.print_exc(file=log)
                raise
            finally:
                faulthandler.disable()
    except Exception as exc:
        windll.user32.MessageBoxW(None, f"{exc}\n\nDettagli in {logfile}", "Microduck Studio", 0x10)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
