"""Use the native Qt controls and save screenshots of the verified Windows flows."""

import argparse
import csv
from math import degrees
from pathlib import Path
import time

from PySide6.QtWidgets import QApplication

from desktop.main import Studio
from simulation.verify_gait import LIMITS, WALK_S


def poll(app, seconds) -> None:
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        app.processEvents()
        time.sleep(0.005)


def measure_walk(app, studio) -> float:
    start = studio.twin.state()
    deadline = time.perf_counter() + 30.0
    while studio.twin.data.time < start["time_s"] + WALK_S - 1e-8:
        assert studio.running and time.perf_counter() < deadline
        poll(app, 0.02)
    studio.play_button.click()
    end = studio.twin.state()
    return (end["xyz_m"][0] - start["xyz_m"][0]) / (end["time_s"] - start["time_s"])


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
        studio.navigate("Gemello digitale")
        app.processEvents()
        studio.update_loop()
        assert abs(studio.twin.measure()["aabb_size_m"][2] - 0.250) < 1e-5
        assert studio.twin.scene_name == "becco" and len(studio.twin.motor_names) == 15
        assert studio.beak.isVisible()
        studio.start_recording(out / "telemetria-ui.csv")
        studio.walk_button.click()
        fast = measure_walk(app, studio)
        assert abs(fast - 0.25) < LIMITS["absolute_speed_error_mps"], fast
        studio.stop_recording()
        with (out / "telemetria-ui.csv").open(encoding="utf-8") as stream:
            samples = list(csv.DictReader(stream))
        assert len(samples) >= 250
        assert all(float(row["requested_vx_mps"]) == 0.25 for row in samples)
        assert max(float(row["policy_vx_mps"]) for row in samples) > 0.4
        assert float(samples[-1]["positive_mechanical_work_j"]) > 0
        studio.grab().save(str(out / "studio.png"))

        studio.reset()
        assert not studio.running and abs(studio.twin.measure()["aabb_size_m"][2] - 0.250) < 1e-5
        studio.start_recording(out / "telemetria-ui-015.csv")
        studio.axes[0].setValue(0.15)
        studio.play_button.click()
        slow = measure_walk(app, studio)
        assert abs(slow - 0.15) < LIMITS["absolute_speed_error_mps"], slow
        studio.halt_button.click()
        studio.step_button.click()
        assert studio.twin.state()["policy_twist"] == [0, 0, 0]
        studio.stop_recording()

        studio.reset()
        studio.axes[2].setValue(0.60)
        studio.step_button.click()
        assert studio.twin.state()["requested_twist"] == [0, 0, 0.60]
        assert studio.twin.state()["policy_twist"][2] > 1.3
        studio.halt_button.click()
        studio.step_button.click()
        assert studio.twin.state()["policy_twist"] == [0, 0, 0]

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
        studio.skill_selector.setCurrentIndex(studio.skill_selector.findData("alpha_ground_pick"))
        studio.skill_button.click()
        jaw = studio.twin.motor_names.index("mouth")
        largest = -180.0
        deadline = time.perf_counter() + 30
        while studio.twin.data.time < 3.40:
            assert studio.running and time.perf_counter() < deadline
            poll(app, 0.012)
            largest = max(largest, degrees(studio.twin.state()["joint_rad"][jaw]))
        studio.play_button.click()
        assert largest >= 24 and degrees(studio.twin.state()["joint_rad"][jaw]) < -3
        assert studio.twin.policy == studio.twin.gait
        studio.grab().save(str(out / "ground-pick.png"))
        studio.beak.setValue(100)
        studio.play_button.click()
        poll(app, 2)
        studio.play_button.click()
        assert studio.twin.state()["joint_rad"][jaw] > 0.46
        studio.grab().save(str(out / "becco.png"))
        studio.cut_torque()
        studio.step_once()
        assert not studio.twin.torque
        assert not studio.twin.data.ctrl.any()

        studio.navigate("Elettronica")
        assert "HAT" in studio.references.toPlainText()
        studio.navigate("Diagnostica")
        assert studio.diagnostics.run_button.isVisible()
        if args.training:
            studio.navigate("Addestramento")
            studio.training.start_button.click()
            deadline = time.perf_counter() + 120
            while not studio.training.start_button.isEnabled() and time.perf_counter() < deadline:
                poll(app, 0.2)
            (out / "ppo-ui.log").write_text(studio.training.log.toPlainText(), encoding="utf-8")
            assert studio.training.status.text() == "Verifica GPU completata", studio.training.status.text()
            studio.grab().save(str(out / "addestramento.png"))
        print(f"Interfaccia verificata. Avanzamento {slow:.4f} m/s a 0.15 e {fast:.4f} m/s a 0.25 m/s. "
              f"{len(samples)} campioni. Apertura in presa {largest:.2f}°, viewport, sensori e arresto.")
    finally:
        studio.close()


if __name__ == "__main__":
    main()
