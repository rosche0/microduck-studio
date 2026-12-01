"""Use the native Qt controls and save screenshots of the verified Windows flows."""

import argparse
import csv
from pathlib import Path
import time

from PySide6.QtWidgets import QApplication

from desktop.main import Studio


def poll(app, seconds) -> None:
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        app.processEvents()
        time.sleep(0.005)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/desktop"))
    parser.add_argument("--training", action="store_true")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    studio = Studio()
    try:
        studio.show()
        app.processEvents()
        studio.update_loop()
        assert abs(studio.twin.measure()["aabb_size_m"][2] - 0.250) < 1e-5
        origin = studio.twin.state()["xyz_m"][0]
        studio.start_recording(out / "telemetria-ui.csv")
        studio.walk_button.click()
        poll(app, 4)
        studio.play_button.click()
        assert studio.twin.state()["xyz_m"][0] - origin > 0.1
        studio.stop_recording()
        with (out / "telemetria-ui.csv").open(encoding="utf-8") as stream:
            samples = list(csv.DictReader(stream))
        assert len(samples) > 100
        assert float(samples[-1]["positive_mechanical_work_j"]) > 0
        studio.grab().save(str(out / "studio.png"))

        studio.navigate("Meccanica")
        qpos = studio.twin.data.qpos.copy()
        studio.preview_joint(0, 10.0)
        assert (studio.twin.data.qpos == qpos).all()
        assert abs(studio.preview.qpos[studio.twin.motor_q[0]] - 0.174533) < 1e-6
        studio.viewport.open_shell = True
        studio.viewport.explosion = 0.7
        studio.viewport.render(studio.preview, inspection=True)
        studio.grab().save(str(out / "meccanica.png"))

        studio.navigate("Sensori")
        studio.sensors.refresh(studio.twin)
        app.processEvents()
        assert len(studio.sensors.depth.distances) == 64
        assert not studio.sensors.image.pixmap().isNull()
        camera = studio.sensors.camera.camera
        axis = -studio.twin.data.cam_xmat[camera].reshape(3, 3)[:, 2]
        tof = studio.twin.data.site("tof").xmat.reshape(3, 3)[:, 0]
        assert axis @ tof > 0.95
        studio.grab().save(str(out / "sensori.png"))
        studio.navigate("Telemetria")
        app.processEvents()
        studio.grab().save(str(out / "telemetria.png"))

        studio.navigate("Gemello digitale")
        studio.scene_box.setCurrentIndex(studio.scene_box.findData("appartamento"))
        assert studio.twin.scene_name == "appartamento"
        studio.scene_box.setCurrentIndex(studio.scene_box.findData("becco"))
        assert studio.twin.scene_name == "becco"
        assert studio.beak.isVisible()
        studio.beak.setValue(100)
        studio.play_button.click()
        poll(app, 2)
        studio.play_button.click()
        assert studio.twin.state()["joint_rad"][9] > 0.46
        studio.grab().save(str(out / "becco.png"))
        studio.cut_torque()
        studio.step_once()
        assert not studio.twin.torque
        assert not studio.twin.data.ctrl.any()

        studio.navigate("Elettronica")
        assert "HAT" in studio.references.toPlainText()
        studio.navigate("Diagnostica")
        assert "Collaudo" in studio.references.toPlainText()
        if args.training:
            studio.navigate("Addestramento")
            studio.training.start_button.click()
            deadline = time.perf_counter() + 120
            while not studio.training.start_button.isEnabled() and time.perf_counter() < deadline:
                poll(app, 0.2)
            (out / "ppo-ui.log").write_text(studio.training.log.toPlainText(), encoding="utf-8")
            assert studio.training.status.text() == "Prova PPO completata", studio.training.status.text()
            studio.grab().save(str(out / "addestramento.png"))
        print(f"Interfaccia verificata. {len(samples)} campioni di telemetria, viewport, becco, sensori e arresto.")
    finally:
        studio.close()


if __name__ == "__main__":
    main()
