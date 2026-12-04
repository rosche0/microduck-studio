"""Verify the Project dashboard, live measurement, and the actual PDF export dialog."""

import argparse
import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from desktop.main import Studio
from models.paths import RUNS
from tests.verify_controls import Destinations, with_dialog


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=RUNS / "progetto")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    target = out / "Microduck-Studio-Rapporto.pdf"
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs)
    app = QApplication([])
    studio = Studio()
    try:
        studio.resize(1400, 850)
        studio.show()
        QTest.qWait(120)
        studio.group_buttons["Progetto"].click()
        project = studio.project
        assert studio.page == "Statistiche" and project.isVisible()
        initial = project.snapshot
        assert initial.badges[0][1] == "250,000 mm"
        assert len(initial.joints) == 15 and not initial.image.isNull()
        assert len(initial.trials) == 3 and len(initial.engineering) == 4
        mood_check = next(section for section in initial.trials if section.title == "Emozioni")
        moods = dict(mood_check.rows)
        assert all(mood in moods for mood in ("Contento", "Spaventato", "Curioso", "Stanco", "Offeso", "Annoiato"))
        assert "0.13.0" in mood_check.source
        app.processEvents()
        assert studio.grab().save(str(out / "progetto.png"))
        studio.group_buttons["Simula"].click()
        for _ in range(10):
            studio.step_button.click()
        sim_time = studio.twin.state()["time_s"]
        studio.group_buttons["Progetto"].click()
        assert project.snapshot.live[1].rows[0][1] != initial.live[1].rows[0][1]
        assert sim_time >= .19
        target.unlink(missing_ok=True)
        with_dialog(project.export_button.click, target)
        assert project.last_pdf == target and project.open_button.isEnabled(), project.status.text()
        assert target.read_bytes().startswith(b"%PDF-")
        receiver = Destinations()
        QDesktopServices.setUrlHandler("file", receiver, "receive")
        try:
            project.open_button.click()
            assert Path(receiver.urls[0].toLocalFile()) == target
        finally:
            QDesktopServices.unsetUrlHandler("file")
        studio.resize(1010, 670)
        QTest.qWait(120)
        assert project.export_button.isVisible() and project.scroll.horizontalScrollBar().maximum() == 0
        assert studio.grab().save(str(out / "progetto-compatto.png"))
        project.scroll.verticalScrollBar().setValue(project.scroll.verticalScrollBar().maximum())
        app.processEvents()
        assert studio.grab().save(str(out / "progetto-giunti.png"))
        report = {"home_height_mm": initial.badges[0][1], "joints": len(initial.joints),
                  "trial_sections": len(initial.trials), "engineering_sections": len(initial.engineering),
                  "refreshed_sim_s": sim_time, "pdf_bytes": target.stat().st_size,
                  "saved_and_opened": True, "compact_width": studio.width(), "moods": moods}
        (out / "verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2))
    finally:
        studio.close()
        app.processEvents()


if __name__ == "__main__":
    main()
