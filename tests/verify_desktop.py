"""Use the native Qt controls and save screenshots of the verified Windows flows."""

import argparse
import csv
from dataclasses import asdict
import json
from math import degrees
from pathlib import Path
import time

import mujoco as mj
from PySide6.QtWidgets import QApplication

from desktop.main import Studio
from simulation.getup_trial import GetUpTrial
from simulation.push_trial import END, PUSH_TICKS, PushTrial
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


def measure_push(app, studio, out: Path) -> None:
    assert studio.push_button.isVisible() and studio.push_button.isEnabled()
    studio.push_button.click()
    studio.play_button.click()
    paused_tick = studio.twin.tick_count
    poll(app, 0.1)
    assert studio.twin.tick_count == paused_tick and "in pausa" in studio.trial_status.text()
    studio.halt_button.click()
    assert studio.motion_trial is None and "interrotta" in studio.trial_status.text()
    assert studio.push_button.isEnabled() and not studio.twin.data.xfrc_applied.any()

    studio.push_button.click()
    studio.navigate("Meccanica")
    assert studio.motion_trial is None and not studio.running
    studio.navigate("Gemello digitale")

    studio.push_button.click()
    trial = studio.motion_trial
    deadline = time.perf_counter() + 24
    arrow_captured = False
    while trial.result is None:
        assert time.perf_counter() < deadline and studio.running and studio.motion_trial is trial, studio.message.text()
        poll(app, 0.009)
        if trial.phase == "push" and not arrow_captured:
            studio.update_viewport()
            scene = studio.viewport.renderer.scene
            arrow_captured = (scene.geoms[scene.ngeom - 1].type == mj.mjtGeom.mjGEOM_ARROW
                              and studio.grab().save(str(out / "spinta-laterale.png")))
            if arrow_captured:
                studio.play_button.click()
                paused_tick = trial.tick
                poll(app, 0.15)
                assert trial.tick == paused_tick and not studio.twin.data.xfrc_applied.any()
                studio.play_button.click()
    result = trial.result
    assert arrow_captured and not result.issues, (arrow_captured, result)
    assert sum(sample.applied_force_n > 0 for sample in trial.samples) == PUSH_TICKS
    assert studio.push_button.isEnabled() and studio.running and studio.twin.tick_count >= END
    assert "Equilibrio recuperato" in studio.trial_status.text() and not studio.twin.data.xfrc_applied.any()
    after_x = studio.twin.data.xpos[studio.twin.trunk, 0]
    poll(app, 0.35)
    assert studio.twin.data.xpos[studio.twin.trunk, 0] > after_x + 0.04
    assert studio.grab().save(str(out / "spinta-recupero.png"))
    (out / "spinta-misure.json").write_text(json.dumps(asdict(result), indent=2) + "\n", encoding="utf-8")
    studio.reset()
    assert studio.motion_trial is None and studio.trial_status.isHidden()
    studio.motion_trial = PushTrial(studio.twin, force_n=3.0)
    for _ in range(END):
        studio.step_once()
    assert "Prova fuori soglia" in studio.trial_status.text(), studio.trial_status.text()
    studio.reset()
    print(f"Spinta in Simula verificata. {result.impulse_ns:.3f} N·s, "
          f"recupero {result.recovery_after_pulse_s:.2f} s, marcia finale {result.after_mps:.4f} m/s.")


def measure_getup(app, studio, out: Path) -> None:
    assert studio.getup_button.isVisible() and studio.getup_button.isEnabled()
    studio.getup_button.click()
    trial = studio.motion_trial
    assert isinstance(trial, GetUpTrial) and not studio.push_button.isEnabled()
    phases = set()
    ground_captured = False
    deadline = time.perf_counter() + 30
    while trial.result is None:
        assert time.perf_counter() < deadline and studio.running and studio.motion_trial is trial, studio.message.text()
        poll(app, 0.015)
        phases.add(trial.phase)
        sample = trial.samples[-1]
        if trial.phase == "rise" and sample.fallen and sample.tilt_deg >= 90 and not ground_captured:
            studio.update_viewport()
            ground_captured = studio.grab().save(str(out / "rialzata-a-terra.png"))
    result = trial.result
    assert {"walk", "push", "fall", "rise", "resume"} <= phases and ground_captured
    assert not result.issues and studio.getup_button.isEnabled() and studio.running, result
    assert "Si è rialzato" in studio.trial_status.text() and not studio.twin.data.xfrc_applied.any()
    end = studio.twin.data.xpos[studio.twin.trunk, :2].copy()
    poll(app, 0.35)
    assert (studio.twin.data.xpos[studio.twin.trunk, :2] - end) @ trial.forward > 0.04
    assert studio.grab().save(str(out / "rialzata-ripartenza.png"))
    (out / "rialzata-misure.json").write_text(json.dumps(asdict(result), indent=2) + "\n", encoding="utf-8")
    studio.reset()
    assert studio.motion_trial is None and studio.trial_status.isHidden()
    print(f"Rialzata in Simula verificata. {result.rise_s:.2f} s dal contatto, "
          f"ripartenza {result.walked_m:.3f} m a {result.final_speed_mps:.4f} m/s nel secondo finale.")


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
        assert not studio.push_button.isEnabled() and not studio.getup_button.isEnabled()
        studio.scene_box.setCurrentIndex(studio.scene_box.findData("becco"))
        assert studio.twin.scene_name == "becco"
        assert studio.beak.isVisible()
        measure_push(app, studio, out)
        measure_getup(app, studio, out)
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
            studio.training.smoke_button.click()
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
