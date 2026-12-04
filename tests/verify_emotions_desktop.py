"""Verify the Simula controls and measure expressive MuJoCo motion."""

import argparse
import csv
import json
from math import degrees
from pathlib import Path

import numpy as np
from PySide6.QtCore import QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from desktop.main import Studio
from models.paths import RUNS
from simulation.expressions import IDLE_TICKS, HEAD_JOINTS, Emotion
from simulation.getup_trial import GetUpTrial
from simulation.lift_trial import LiftTrial
from simulation.policies import CONTROL_HZ
from simulation.push_trial import PushTrial


JOINTS = (*HEAD_JOINTS, "mouth")


def run(studio: Studio, ticks: int) -> None:
    for _ in range(ticks):
        studio.simulate_step()


def reset(studio: Studio) -> None:
    studio.reset()
    run(studio, 60)
    assert studio.emotions.reactions.emotion == Emotion.CALM


def choose_menu_action(studio: Studio) -> str:
    controls = studio.emotions
    activated = []

    def choose() -> None:
        if controls.menu.isVisible():
            QTest.mouseClick(controls.menu, Qt.MouseButton.LeftButton,
                             pos=controls.menu.actionGeometry(controls.pet).center())
            activated.append(controls.status.text())
        controls.menu.hide()

    QTimer.singleShot(100, choose)
    QTest.mouseClick(controls.menu_button, Qt.MouseButton.LeftButton)
    QTest.qWait(120)
    assert len(activated) == 1
    return activated[0]


def relative_head(studio: Studio) -> np.ndarray:
    data = studio.twin.data
    trunk = data.xmat[studio.twin.trunk].reshape(3, 3)
    return trunk.T @ data.body("jaw_soft").xmat.reshape(3, 3)


def screenshot(studio: Studio, destination: Path) -> None:
    studio.viewport.render(studio.twin.data)
    studio.refresh_view_details()
    QTest.qWait(20)
    assert studio.grab().save(str(destination))


def measure_gestures(studio: Studio, out: Path) -> dict:
    controls = studio.emotions
    results = {}
    with (out / "gesture-traces.csv").open("w", newline="", encoding="utf-8") as file:
        csv_trace = csv.writer(file)
        csv_trace.writerow(("emotion", "time_s", *JOINTS, "head_relative_deg", "upright"))
        for emotion, action in controls.previews.items():
            reset(studio)
            neutral_head = relative_head(studio)
            angles = []
            turns = []
            upright = []
            action.trigger()
            assert controls.reactions.emotion == emotion and emotion.value in controls.status.text()
            assert studio.running
            for tick in range(210):
                studio.simulate_step()
                data = studio.twin.data
                pose = [degrees(data.joint(joint).qpos[0]) for joint in JOINTS]
                rotation = neutral_head.T @ relative_head(studio)
                angle = degrees(np.arccos(np.clip((rotation.trace() - 1) / 2, -1, 1)))
                balance = float(data.xmat[studio.twin.trunk, 8])
                angles.append(pose)
                turns.append(angle)
                upright.append(balance)
                csv_trace.writerow((emotion.value, (tick + 1) / CONTROL_HZ, *pose, angle, balance))
                if tick == {Emotion.OFFENDED: 56, Emotion.HAPPY: 37, Emotion.SCARED: 25,
                            Emotion.CURIOUS: 77, Emotion.TIRED: 85, Emotion.BORED: 86}[emotion]:
                    screenshot(studio, out / f"{emotion.value.lower()}.png")
            series = np.asarray(angles)
            spans = np.ptp(series, axis=0)
            beak = series[:, -1]
            minimum_head_turn = 3 if emotion == Emotion.TIRED else 6
            assert max(turns) >= minimum_head_turn and spans[-1] >= 6 and min(upright) >= 0.95, (emotion, spans)
            final = Emotion.BORED if emotion == Emotion.BORED else Emotion.CALM
            assert controls.reactions.emotion == final
            results[emotion.value] = {
                "head_max_deg_relative_to_trunk": max(turns), "joint_spans_deg": dict(zip(JOINTS, spans)),
                "beak_peak_deg": float(beak.max()), "beak_peak_time_s": (int(beak.argmax()) + 1) / CONTROL_HZ,
                "beak_opening_pulses": int(np.count_nonzero((beak[1:] >= 8) & (beak[:-1] < 8))),
                "minimum_upright": min(upright),
            }
    assert results["Offeso"]["joint_spans_deg"]["head_yaw"] >= 28
    assert results["Contento"]["beak_opening_pulses"] >= 2 and results["Contento"]["head_max_deg_relative_to_trunk"] >= 8
    assert results["Spaventato"]["beak_peak_deg"] >= 21 and results["Spaventato"]["beak_peak_time_s"] <= .75
    assert results["Curioso"]["joint_spans_deg"]["head_roll"] >= 10
    assert results["Stanco"]["beak_opening_pulses"] == 1 and results["Stanco"]["beak_peak_time_s"] > 1.15
    assert results["Annoiato"]["beak_peak_time_s"] > 1.2
    return results


def events(studio: Studio, out: Path) -> dict:
    controls = studio.emotions
    reset(studio)
    assert choose_menu_action(studio) == "Contento · carezza"
    run(studio, 45)
    controls.attention.trigger()
    assert controls.status.text() == "Curioso · richiamo"
    studio.play_button.click()
    paused = controls.reactions.tick
    QTest.qWait(130)
    studio.update_loop()
    assert controls.reactions.tick == paused and controls.reactions.emotion == Emotion.CURIOUS

    reset(studio)
    trace = out / "reazioni-telemetria.csv"
    studio.start_recording(trace)
    controls.push.trigger()
    impulses = []
    for _ in range(65):
        studio.simulate_step()
        if studio.twin.last_nudge_n:
            impulses.append(studio.twin.last_nudge_n)
    assert len(impulses) == 8 and controls.status.text() == "Spaventato · spinta"
    assert not studio.twin.data.xfrc_applied.any()
    controls.push.trigger()
    run(studio, 8)
    assert controls.status.text() == "Offeso · spinte ravvicinate"
    studio.stop_recording()
    with trace.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert rows[-1]["emotion"] == Emotion.OFFENDED and rows[-1]["emotion_reason"] == "spinte ravvicinate"

    studio.reset()
    studio.play_button.click()
    run(studio, IDLE_TICKS - 1)
    assert controls.status.text() == Emotion.CALM.value
    run(studio, 1)
    assert controls.status.text() == "Annoiato · nessuna interazione"
    idle_time = studio.twin.data.time
    studio.resize(1010, 670)
    QTest.qWait(50)
    assert controls.status.width() >= controls.status.fontMetrics().horizontalAdvance(controls.status.text()) + 20
    studio.resize(1340, 850)
    controls.pet.trigger()
    assert controls.status.text() == "Contento · carezza"

    studio.push_button.click()
    push = studio.motion_trial
    assert isinstance(push, PushTrial) and not controls.pet.isEnabled()
    for _ in range(350):
        studio.simulate_step()
        if push.result is not None:
            break
    assert push.result and not push.result.issues and controls.status.text() == "Spaventato · spinta"

    studio.getup_button.click()
    trial = studio.motion_trial
    assert isinstance(trial, GetUpTrial)
    observed_fall = False
    for _ in range(750):
        studio.simulate_step()
        if trial.samples[-1].fallen and not observed_fall:
            assert controls.status.text() == "Spaventato · caduta" and controls.reactions.pose() is None
            screenshot(studio, out / "caduta.png")
            observed_fall = True
        if trial.result is not None:
            break
    assert observed_fall and trial.result and not trial.result.issues
    assert controls.status.text() == "Spaventato · caduta" and controls.reactions.gesture_ticks == 0
    studio.halt_button.click()
    beak = []
    for _ in range(105):
        studio.simulate_step()
        beak.append(degrees(studio.twin.data.joint("mouth").qpos[0]))
    assert np.ptp(beak) >= 20

    studio.lift_button.click()
    lift = studio.motion_trial
    assert isinstance(lift, LiftTrial) and not controls.pet.isEnabled()
    for _ in range(250):
        studio.simulate_step()
        if lift.result is not None:
            break
    assert lift.result and lift.result.passed and not controls.pet.isEnabled()
    assert not studio.running
    studio.cut_torque()
    assert not controls.push.isEnabled() and controls.reactions.emotion == Emotion.CALM
    assert not studio.twin.data.ctrl.any()
    studio.scene_box.setCurrentIndex(studio.scene_box.findData("piano"))
    assert controls.status.text() == Emotion.CALM.value and not controls.pet.isEnabled()
    return {
        "menu_carezza": True, "attention": True, "pause_kept_state": True,
        "gentle_push_ticks": len(impulses), "gentle_push_impulse_ns": sum(impulses) / CONTROL_HZ,
        "repeated_push_offended": True, "idle_s": idle_time,
        "emotion_recorded_in_csv": True,
        "walking_push_caused_fear": True, "floor_contact_caused_fear": observed_fall,
        "fall_at_s": trial.result.fall_at_s, "rise_s": trial.result.rise_s,
        "beak_motion_after_fall_deg": float(np.ptp(beak)),
        "grasp_protected": lift.result.passed, "torque_cut_safe": True, "articulated_beak_required": True,
    }


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=RUNS / "desktop-emotions")
    out = cli.parse_args().out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    studio = Studio()
    try:
        studio.resize(1340, 850)
        studio.show()
        studio.navigate("Gemello digitale")
        studio.timer.stop()
        studio.frame_timer.stop()
        QTest.qWait(120)
        report = {"renderer": studio.viewport.renderer_name, "gestures": measure_gestures(studio, out),
                  "events": events(studio, out)}
        (out / "emotions.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        print(f"Emozioni in Simula verificate. {out}")
    finally:
        studio.close()
        app.processEvents()


if __name__ == "__main__":
    main()
