"""Verify Studio's navigation, file dialogs and engineering shortcuts."""

import argparse
import csv
import json
import os
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Qt, QUrl, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QLineEdit, QMessageBox, QPushButton, QSlider

from ai.fixtures import COMMAND_FILE
from desktop.main import NAVIGATION, Studio
from manufacturing.bom import SOURCE
from models.paths import RUNS
from simulation.twin import SCENE_FILES
from tests.verify_assistant_desktop import wait_panel


def click(parent, caption: str) -> None:
    target = next(item for item in parent.findChildren(QPushButton) if item.text() == caption and item.isVisible())
    assert target.isEnabled(), caption
    target.click()


def with_dialog(action, *answers) -> None:
    pending = list(answers)
    timer = QTimer()
    timer.setInterval(25)

    def answer() -> None:
        dialog = QApplication.activeModalWidget()
        if not pending or dialog is None:
            return
        value = pending.pop(0)
        if isinstance(dialog, QFileDialog):
            dialog.setDirectory(str(value.parent))
            dialog.findChild(QLineEdit, "fileNameEdit").setText(value.name)
            dialog.accept()
        elif isinstance(dialog, QInputDialog):
            dialog.setTextValue(value)
            dialog.accept()
        elif isinstance(dialog, QMessageBox):
            dialog.button(QMessageBox.StandardButton.Yes).click()
        else:
            dialog.reject()
            raise AssertionError(type(dialog))

    timer.timeout.connect(answer)
    QTimer.singleShot(5000, lambda: QApplication.activeModalWidget().reject()
                      if timer.isActive() and QApplication.activeModalWidget() else None)
    timer.start()
    try:
        action()
        assert not pending, pending
    finally:
        timer.stop()


class Destinations(QObject):
    def __init__(self) -> None:
        super().__init__()
        self.urls = []

    @Slot(QUrl)
    def receive(self, url) -> None:
        self.urls.append(url)


def navigation(studio: Studio) -> int:
    count = 0
    for group, pages in NAVIGATION.items():
        studio.group_buttons[group].click()
        assert studio.page == pages[0]
        count += 1
        if len(pages) > 1:
            for page in pages:
                studio.page_buttons[page].click()
                assert studio.page == page and studio.title.text() == page
                count += 1
    for button, page in ((studio.overview.control, "Gemello digitale"), (studio.overview.learn, "Addestramento"),
                         (studio.overview.compare, "Risultati"), (studio.overview.guide, "Guida")):
        studio.group_buttons["Inizio"].click()
        button.click()
        assert studio.page == page
    studio.guide.manual.click()
    assert "Percorso a ostacoli" in studio.guide.document.toPlainText()
    studio.guide.manual.click()
    assert "Metti in moto il paperotto" in studio.guide.document.toPlainText()
    studio.guide.open_link(QUrl("../training/README.md"))
    assert "Addestramento locale" in studio.guide.document.toPlainText()
    for caption, page in (("Apri Simula", "Gemello digitale"), ("Apri Assistente", "Assistente"),
                          ("Apri Addestra", "Addestramento")):
        studio.group_buttons["Guida"].click()
        click(studio.guide, caption)
        assert studio.page == page
    for caption, panel in (("Opzioni e checkpoint", studio.training.advanced), ("Mostra log", studio.training.log)):
        assert not panel.isVisible()
        click(studio.training, caption)
        assert panel.isVisible(), caption
        click(studio.training, caption)
        assert not panel.isVisible(), caption
    return count


def simulation(studio: Studio, out: Path) -> dict:
    studio.group_buttons["Simula"].click()
    for scene in SCENE_FILES:
        studio.scene_box.setCurrentIndex(studio.scene_box.findData(scene))
        assert studio.twin.scene_name == scene, studio.message.text()
        tick = studio.twin.tick_count
        studio.step_button.click()
        assert studio.twin.tick_count == tick + 1
    studio.scene_box.setCurrentIndex(studio.scene_box.findData("percorso"))
    seed = studio.course_seed.value()
    studio.course_randomize.click()
    assert studio.course_seed.value() != seed
    studio.course_overview.click()
    assert not studio.viewport.follow
    studio.center_button.click()
    assert studio.viewport.follow and not studio.course_overview.isChecked()
    studio.scene_box.setCurrentIndex(studio.scene_box.findData("becco"))
    studio.page_buttons["Meccanica"].click()
    click(studio, "Ripristina posa di ispezione")
    slider = next(widget for widget in studio.inspector.findChildren(QSlider) if widget.isVisible())
    slider.setValue(60)
    assert studio.viewport.explosion == 0.6
    studio.color.setCurrentText("Sky")
    studio.color.setCurrentIndex(0)
    studio.page_buttons["Sensori"].click()
    studio.sensors.refresh(studio.twin)
    assert len(studio.sensors.depth.distances) == 64 and not studio.sensors.image.pixmap().isNull()
    studio.page_buttons["Telemetria"].click()
    path = out / "telemetria-dialogo.csv"
    with_dialog(studio.record_toggle.click, path)
    assert studio.recording is not None
    studio.group_buttons["Simula"].click()
    studio.step_button.click()
    studio.page_buttons["Telemetria"].click()
    studio.record_toggle.click()
    with path.open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 1 and rows[0]["scene"] == "becco"
    return {"scenes": list(SCENE_FILES), "tof_zones": len(studio.sensors.depth.distances), "csv_rows": len(rows)}


def assistant(app, studio: Studio, fixtures: Path) -> dict:
    studio.load_scene("palla")
    studio.group_buttons["Progetto"].click()
    studio.page_buttons["Assistente"].click()
    pane = studio.assistant
    pane.audio_enabled.setChecked(False)
    assert pane.ready_models and not pane.install_button.isVisible()
    with_dialog(pane.audio_button.click, fixtures / COMMAND_FILE)
    wait_panel(app, pane)
    assert pane.engine.memory.recent(1) and not studio.running
    pane.camera_button.click()
    wait_panel(app, pane)
    assert pane.latest is not None and not pane.preview.pixmap().isNull()
    with_dialog(pane.image_button.click, fixtures / "coco-cats.jpg")
    wait_panel(app, pane)
    assert sum(item.label == "cat" for item in pane.detections) == 2, pane.status.text()
    with_dialog(pane.enroll_button.click, "Profilo collaudo", fixtures / "face-a1.jpg")
    wait_panel(app, pane)
    assert "Profilo collaudo" in pane.engine.memory.faces()
    with_dialog(lambda: click(pane, "Cancella volti"), True)
    with_dialog(lambda: click(pane, "Cancella comandi"), True)
    assert not pane.engine.memory.faces() and not pane.engine.memory.recent(1)
    pane.motion.setChecked(True)
    click(pane, "Ferma il gemello")
    assert not pane.motion.isChecked()
    return {"audio_dialog": True, "camera_button": True, "cats": 2, "face_saved_and_cleared": True}


def destinations(studio: Studio, out: Path) -> list[str]:
    opened = Destinations()
    QDesktopServices.setUrlHandler("file", opened, "receive")
    QDesktopServices.setUrlHandler("https", opened, "receive")
    try:
        studio.page_buttons["Componenti"].click()
        path = out / "distinta-dialogo.csv"
        with_dialog(lambda: click(studio.parts, "Esporta CSV"), path)
        assert path.read_bytes() == SOURCE.read_bytes()
        click(studio.parts, "Riferimento Pollen")
        studio.parts.search.setText("XL330")
        row = next(i for i in range(studio.parts.table.rowCount()) if not studio.parts.table.isRowHidden(i))
        studio.parts.table.setCurrentCell(row, 1)
        studio.parts.source_button.click()
        studio.page_buttons["Elettronica"].click()
        click(studio.electronics, "File KiCad")
        studio.page_buttons["Diagnostica"].click()
        click(studio.diagnostics, "Collaudo di riferimento")
        studio.page_buttons["Runtime"].click()
        click(studio.runtime_panel, "Apri firmware")
        studio.page_buttons["Produzione"].click()
        click(studio.manufacturing, "Note di produzione")
        studio.group_buttons["Guida"].click()
        click(studio.guide, "Apri dati e registro")
        assert len(opened.urls) == 7, [url.toString() for url in opened.urls]
        assert all(Path(url.toLocalFile()).exists() for url in opened.urls if url.isLocalFile())
        assert sum(url.scheme() == "https" for url in opened.urls) == 1
        return [Path(url.toLocalFile()).name if url.isLocalFile() else url.host() for url in opened.urls]
    finally:
        QDesktopServices.unsetUrlHandler("file")
        QDesktopServices.unsetUrlHandler("https")


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=RUNS / "control-audit")
    cli.add_argument("--fixtures", type=Path, required=True)
    args = cli.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    os.environ["MICRODUCK_ASSISTANT_DATA"] = str(out / "assistant-audit")
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs)
    app = QApplication([])
    studio = Studio()
    try:
        studio.resize(1010, 670)
        studio.show()
        QTest.qWait(120)
        report = {"navigation_clicks": navigation(studio), "simulation": simulation(studio, out),
                  "assistant": assistant(app, studio, args.fixtures.resolve()), "opened_targets": destinations(studio, out)}
        (out / "controls.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Controlli nativi verificati. {out}")
    finally:
        studio.close()
        app.processEvents()


if __name__ == "__main__":
    main()
