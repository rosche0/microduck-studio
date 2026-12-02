"""Start the Windows desktop and surface errors normally hidden by pythonw."""

import argparse
from contextlib import redirect_stderr, redirect_stdout
from ctypes import windll
from datetime import datetime
import faulthandler
from pathlib import Path
import sys
import traceback

from desktop.version import VERSION
from models.paths import INSTALLED, PROFILE, RUNS


def start_studio(window_factory) -> int:
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from desktop.instance import Instance

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--addestramento", action="store_true", help="Apri la pagina Addestramento.")
    cli.add_argument("--guida", action="store_true", help="Apri la guida rapida.")
    cli.add_argument("--confronto", type=Path, help="Apri un rapporto salvato con le traiettorie dei checkpoint.")
    options, qt_args = cli.parse_known_args()
    app = QApplication([sys.argv[0], *qt_args])
    app.setApplicationName("Microduck Studio")
    app.setApplicationVersion(VERSION)
    app.setWindowIcon(QIcon(str(Path(__file__).with_name("studio.ico"))))
    page = "Addestramento" if options.addestramento else "Guida" if options.guida else None
    activation = {"report": str(options.confronto.resolve()) if options.confronto else None, "page": page}
    instance = Instance(PROFILE, app)
    try:
        if not instance.claim():
            instance.forward(activation)
            return 0
        # A second launch only needs Qt and the local channel. Keep the models in the original window.
        from models.sources import verify

        verify()
        if window_factory is None:
            from desktop.main import Studio

            window_factory = Studio
        window = window_factory()
        instance.activated.connect(window.handle_activation)
        window.show()
        window.handle_activation(activation)
        return app.exec()
    finally:
        instance.close()


def main(window_factory=None) -> int:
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
                return start_studio(window_factory)
            except Exception:
                traceback.print_exc(file=log)
                raise
            finally:
                faulthandler.disable()
    except Exception as exc:
        repair = "\n\nSe il problema si ripete, chiudi Studio e riapri il setup." if INSTALLED else ""
        windll.user32.MessageBoxW(None, f"{exc}{repair}\n\nDettagli in {logfile}", "Microduck Studio", 0x10)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
