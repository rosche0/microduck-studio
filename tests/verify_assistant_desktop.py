"""Verify the Qt assistant with a human command recording and official quacks."""

import argparse
import json
import os
from pathlib import Path
from time import perf_counter

from PySide6.QtWidgets import QApplication

from ai.fixtures import COMMAND_FILE
from ai.sounds import Cue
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
    cli.add_argument("--out", type=Path, default=Path("runs/assistant-desktop"))
    cli.add_argument("--audio-device", action="store_true")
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
        panel.audio_enabled.setChecked(False)
        panel.input.setText("Bravissimo")
        panel.send_button.click()
        assert panel.last_cue == Cue.HAPPY

        panel.input.setText("Cammina avanti")
        panel.send_button.click()
        assert studio.twin.state()["requested_twist"] == [0, 0, 0]
        assert not studio.running
        assert panel.last_cue == Cue.ERROR
        panel.motion.setChecked(True)
        panel.transcribe_file((args.fixtures / COMMAND_FILE).resolve())
        wait_panel(app, panel)
        assert studio.running and panel.last_cue == Cue.CONFIRM, panel.status.text()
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
        panel.input.setText("Cosa vedi?")
        panel.send_button.click()
        wait_panel(app, panel)
        assert panel.last_cue == Cue.CURIOUS and "Palla" in panel.latest, panel.status.text()
        assert any(item.label == "palla" for item in panel.detections)
        studio.grab().save(str(args.out / "camera-ai.png"))
        heard_frames = None
        if args.audio_device:
            panel.cues.setCurrentIndex(panel.cues.findData(Cue.CONFIRM.value))
            panel.audition()
            wait_panel(app, panel)
            assert panel.last_played_frames == 38399, panel.status.text()
            heard_frames = panel.last_played_frames
        (args.out / "desktop.json").write_text(json.dumps({
            "voice_command_travel_m": movement, "audition_frames": heard_frames,
            "gates": ["happy", "disarmed_error", "audio_file_to_motion", "confirmation", "expiry", "stop",
                      "image_overlay", "camera_overlay", "curiosity"],
        }, indent=2) + "\n", encoding="utf-8")
        print(f"Interfaccia Assistente verificata. Comando vocale {movement:.3f} m.")
    finally:
        studio.close()


if __name__ == "__main__":
    main()
