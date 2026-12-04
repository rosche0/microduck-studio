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


def startup_panel(icon):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
    from PySide6.QtWidgets import QSplashScreen

    banner = QPixmap(426, 144)
    banner.fill(QColor("#1d2025"))
    painter = QPainter(banner)
    painter.drawPixmap(24, 33, icon.pixmap(62, 62))
    painter.setFont(QFont("Segoe UI", 22, QFont.Weight.DemiBold))
    painter.setPen(QColor("#f5f2e9"))
    painter.drawText(105, 71, "Microduck Studio")
    painter.end()
    panel = QSplashScreen(banner)
    panel.showMessage("Verifica delle risorse locali…",
                      Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter, QColor("#c6d1de"))
    panel.show()
    return panel


def start_studio(window_factory) -> int:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QIcon
    from PySide6.QtWidgets import QApplication

    from desktop.instance import Instance

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--addestramento", action="store_true", help="Apri la pagina Addestramento.")
    cli.add_argument("--guida", action="store_true", help="Apri la guida rapida.")
    cli.add_argument("--vita", action="store_true", help="Apri la scena autonoma Vita.")
    cli.add_argument("--confronto", type=Path, help="Apri un rapporto salvato con le traiettorie dei checkpoint.")
    options, qt_args = cli.parse_known_args()
    app = QApplication([sys.argv[0], *qt_args])
    app.setApplicationName("Microduck Studio")
    app.setApplicationVersion(VERSION)
    icon = QIcon(str(Path(__file__).with_name("studio.ico")))
    app.setWindowIcon(icon)
    page = next((name for selected, name in ((options.addestramento, "Addestramento"), (options.guida, "Guida"),
                                             (options.vita, "Vita")) if selected), None)
    activation = {"report": str(options.confronto.resolve()) if options.confronto else None, "page": page}
    instance = Instance(PROFILE, app)
    panel = None
    window = None
    pending = []

    def activate(request):
        if window is None:
            pending.append(request)
        else:
            window.handle_activation(request)

    try:
        if not instance.claim():
            instance.forward(activation)
            return 0
        instance.activated.connect(activate)
        panel = startup_panel(icon)
        app.processEvents()
        # A second launch only needs Qt and the local channel. Keep the models in the original window.
        from models.sources import verify

        verify()
        panel.showMessage("Apertura del simulatore…",
                          Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter, QColor("#c6d1de"))
        app.processEvents()
        if window_factory is None:
            from desktop.main import Studio

            window_factory = Studio
        window = window_factory()
        window.show()
        panel.finish(window)
        panel = None
        window.handle_activation(activation)
        for request in pending:
            window.handle_activation(request)
        pending.clear()
        return app.exec()
    finally:
        if panel is not None:
            panel.close()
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
