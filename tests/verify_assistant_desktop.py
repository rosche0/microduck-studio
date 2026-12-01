"""Verify the Qt assistant with its real dialogue, speech and camera paths."""

import argparse
import json
import os
from pathlib import Path
from time import perf_counter

from PySide6.QtWidgets import QApplication

from ai.vision import image_rgb
from desktop.main import Studio
from tests.verify_desktop import poll


def wait_panel(app, panel) -> None:
    deadline = perf_counter() + 55
    while panel.busy and perf_counter() < deadline:
        poll(app, 0.06)
    if panel.busy:
        raise TimeoutError(panel.status.text())


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fixtures", type=Path, required=True)
    cli.add_argument("--audio", type=Path, required=True)
    cli.add_argument("--out", type=Path, default=Path("runs/assistant-desktop"))
    args = cli.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    os.environ["MICRODUCK_ASSISTANT_DATA"] = str(args.out.resolve() / "data")
    app = QApplication([])
    studio = Studio()
    try:
        studio.show()
        studio.navigate("Assistente")
        panel = studio.assistant
        assert panel.ready_models
        panel.speak.setChecked(False)
        panel.engine.memory.save_preference("note", "Il laboratorio si chiama Quercia Blu.")
        panel.input.setText("Come si chiama il laboratorio che ti ho indicato?")
        start = perf_counter()
        panel.send_button.click()
        wait_panel(app, panel)
        dialogue_s = perf_counter() - start
        assert "quercia blu" in panel.history.toPlainText().casefold(), panel.status.text()

        panel.input.setText("Cammina avanti")
        panel.send_button.click()
        assert studio.twin.state()["requested_twist"] == [0, 0, 0]
        assert not studio.running
        panel.motion.setChecked(True)
        panel.transcribe_file(args.audio.resolve())
        wait_panel(app, panel)
        assert studio.running
        deadline = perf_counter() + 8
        while studio.twin.data.time < 1.9 and perf_counter() < deadline:
            poll(app, 0.05)
        assert studio.twin.state()["xyz_m"][0] > 0.12
        assert studio.twin.state()["requested_twist"] == [0, 0, 0]
        movement = studio.twin.state()["xyz_m"][0]
        panel.halt()
        assert not panel.motion.isChecked()

        panel.analyze(lambda: image_rgb(args.fixtures / "coco-cats.jpg"), "Campione COCO")
        wait_panel(app, panel)
        assert sum(item.label == "cat" for item in panel.detections) == 2, panel.status.text()
        assert not panel.preview.pixmap().isNull()
        studio.grab().save(str(args.out / "assistant.png"))

        studio.load_scene("palla")
        for _ in range(75):
            studio.twin.step()
        panel.camera_button.click()
        wait_panel(app, panel)
        assert "Palla" in panel.latest and any(item.label == "palla" for item in panel.detections), panel.status.text()
        studio.grab().save(str(args.out / "camera-ai.png"))
        backend = panel.engine.dialogue.backend
        (args.out / "desktop.json").write_text(json.dumps({
            "dialogue_wall_s_cold": dialogue_s, "backend": backend, "voice_command_travel_m": movement,
            "gates": ["chat", "arm", "audio_file_to_motion", "expiry", "stop", "image_overlay", "camera_overlay"],
        }, indent=2) + "\n", encoding="utf-8")
        print(f"Interfaccia Assistente verificata con {backend}. Comando vocale {movement:.3f} m.")
    finally:
        studio.close()


if __name__ == "__main__":
    main()
