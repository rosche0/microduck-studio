"""Verify first-use navigation and reopening through the real Windows launcher."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QIcon
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from desktop.instance import Instance
from desktop.main import Studio
from models.paths import ROOT, RUNS


def wait_launches(jobs, profile) -> float:
    start = perf_counter()
    try:
        while any(job.poll() is None for job in jobs) and perf_counter() - start < 25:
            QTest.qWait(20)
        if any(job.poll() != 0 for job in jobs):
            log = profile / "runs" / "startup" / "studio.log"
            raise RuntimeError(log.read_text(encoding="utf-8") if log.exists() else str(jobs))
    finally:
        for job in jobs:
            if job.poll() is None:
                job.terminate()
                job.wait(timeout=5)
    return perf_counter() - start


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=RUNS / "desktop-product")
    parser.add_argument("--comparison", type=Path, help="Exercise a saved, real comparison across launches.")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    app.setWindowIcon(QIcon(str(ROOT / "desktop" / "studio.ico")))
    start = perf_counter()
    window = Studio()
    window.show()
    QTest.qWait(100)
    ready = perf_counter() - start
    try:
        assert window.overview.control.isVisible() and not window.overview.preview.pixmap().isNull()
        assert window.grab().save(str(out / "inizio.png"))
        window.overview.guide.click()
        assert window.page == "Guida"
        document = window.guide.document.toPlainText()
        assert all(text in document for text in ("Prova rialzata", "quattro versi", "Verifica la GPU", "studio.log"))
        assert window.grab().save(str(out / "guida.png"))
        window.guide.manual.click()
        assert "Spinta laterale" in window.guide.document.toPlainText()
        window.guide.document.anchorClicked.emit(QUrl("../training/README.md"))
        assert "Addestramento locale su RTX 4050" in window.guide.document.toPlainText()
        window.guide.manual.click()
        assert "Primi passi" in window.guide.document.toPlainText()
        sim = next(control for control in window.guide.findChildren(QPushButton) if control.text() == "Apri Simula")
        sim.click()
        assert window.page == "Gemello digitale" and window.getup_button.isVisible()
        QTest.keyClick(window, Qt.Key.Key_F1)
        assert window.page == "Guida", window.page
        window.resize(window.minimumSize())
        QTest.qWait(50)
        assert all(control.isVisible() and control.geometry().right() <= window.width()
                   for control in window.group_buttons.values())
        assert window.grab().save(str(out / "guida-compatta.png"))

        with TemporaryDirectory(prefix="studio-instance-") as directory:
            profile = Path(directory)
            received = []
            instance = Instance(profile, app)
            assert instance.claim()
            instance.activated.connect(received.append)
            instance.activated.connect(window.handle_activation)
            executable = Path(sys.executable)
            if executable.with_name("pythonw.exe").is_file():
                executable = executable.with_name("pythonw.exe")
            env = dict(os.environ, MICRODUCK_PROFILE_DIR=str(profile))

            def launch(*options):
                return subprocess.Popen([str(executable), "-B", "-m", "desktop.launcher", *options], cwd=ROOT, env=env)

            try:
                window.showMinimized()
                duplicate_s = wait_launches([launch(), launch("--guida"), launch()], profile)
                assert len(received) == 3 and window.page == "Guida" and not window.isMinimized(), received
                training_s = wait_launches([launch("--addestramento")], profile)
                assert len(received) == 4 and window.page == "Addestramento", received
                comparison_s = None
                if args.comparison is not None:
                    comparison = args.comparison.resolve()
                    assert comparison.is_file(), comparison
                    comparison_s = wait_launches([launch("--confronto", str(comparison))], profile)
                    assert window.page == "Risultati" and window.results.record.currentData() == str(comparison)
            finally:
                instance.close()
            reopened = Instance(profile, app)
            assert reopened.claim()
            reopened.close()
        report = {"initial_window_s": ready, "guide_keyboard": True, "minimum_width": window.width(),
                  "minimum_height": window.height(), "parallel_launches": 3, "one_window": True,
                  "activation_requests": len(received), "parallel_launches_s": duplicate_s,
                  "training_activation_s": training_s, "comparison_activation_s": comparison_s,
                  "lock_reopened": True}
        (out / "product.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report))
    finally:
        window.close()
        app.processEvents()


if __name__ == "__main__":
    main()
