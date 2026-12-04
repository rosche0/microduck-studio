"""Verify the documented motion screen and the same moods in the shared scene."""

import argparse
import json
from math import degrees
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from desktop.main import Studio
from desktop.motions import JOINTS
from models.paths import RUNS
from simulation.expressions import MOODS, Emotion
from simulation.policies import CONTROL_HZ


EXPECTED_LIMITS = np.array([[-90, 60], [-90, 90], [-170, 170], [-25, 25], [-5, 30]])


def angles(twin) -> np.ndarray:
    return np.array([degrees(twin.data.joint(twin.qualified(name)).qpos[0]) for name in JOINTS])


def check_targets(twin) -> None:
    target_angles = np.rad2deg([twin.bam.get_q_target(twin.qualified(joint)) for joint in JOINTS])
    assert np.all(target_angles >= EXPECTED_LIMITS[:, 0] - 1e-8), target_angles
    assert np.all(target_angles <= EXPECTED_LIMITS[:, 1] + 1e-8), target_angles


def record(twin, step, count: int) -> tuple[np.ndarray, float]:
    trace = []
    upright = 1.
    for _ in range(count):
        step()
        check_targets(twin)
        trace.append(angles(twin))
        upright = min(upright, float(twin.data.xmat[twin.trunk, 8]))
    motion = np.array(trace)
    assert np.all(motion >= EXPECTED_LIMITS[:, 0] - .15), motion.min(axis=0)
    assert np.all(motion <= EXPECTED_LIMITS[:, 1] + .15), motion.max(axis=0)
    assert upright > .95, upright
    return motion, upright


def screenshot(studio, out: Path) -> None:
    panel = studio.motion_panel
    panel.viewport.render(panel.twin.data)
    panel.refresh()
    QTest.qWait(20)
    assert studio.grab().save(str(out))


def verify_panel(studio: Studio, out: Path) -> dict:
    studio.group_buttons["Simula"].click()
    studio.page_buttons["Movimenti reali"].click()
    panel = studio.motion_panel
    assert panel.twin is not studio.twin and studio.twin.data.time == 0.
    assert panel.viewport.renderer is not None, panel.error.text()
    assert panel.twin.mouth_slot is not None and not panel.error.isVisible()
    np.testing.assert_allclose(
        [np.rad2deg(panel.twin.model.joint(name).range) for name in JOINTS], EXPECTED_LIMITS, atol=1e-8,
    )
    assert [row.text() for row in panel.limits] == [
        "−90° … +60°", "−90° … +90°", "−170° … +170°", "−25° … +25°", "−5° … +30°",
    ]
    assert not panel.viewport.image.isNull()

    probes = {}
    for axis, (joint, minimum_travel) in enumerate(zip(JOINTS, (10, 10, 22, 5, 22), strict=True)):
        panel.axis.setCurrentIndex(axis)
        panel.slider.setFocus()
        QTest.keyClick(panel.slider, Qt.Key.Key_Home)
        assert panel.slider.value() == panel.slider.minimum()
        low, low_upright = record(panel.twin, panel.step, 100)
        QTest.keyClick(panel.slider, Qt.Key.Key_End)
        assert panel.slider.value() == panel.slider.maximum()
        high, high_upright = record(panel.twin, panel.step, 100)
        angle_a = float(low[-10:, axis].mean())
        angle_b = float(high[-10:, axis].mean())
        assert angle_b - angle_a > minimum_travel, (joint, angle_a, angle_b)
        probes[joint] = {"from_deg": angle_a, "to_deg": angle_b, "minimum_upright": min(low_upright, high_upright)}

    panel.neutral()
    record(panel.twin, panel.step, 60)
    moods = {}
    samples = (31, 19, 80, 83)
    for mood, peak_tick in zip(MOODS, samples, strict=True):
        QTest.mouseClick(panel.mood_buttons[mood], Qt.MouseButton.LeftButton)
        assert panel.status.text() == mood.value
        prefix, upright_a = record(panel.twin, panel.step, peak_tick)
        screenshot(studio, out / f"{mood.value.lower()}.png")
        suffix, upright_b = record(panel.twin, panel.step, 200 - peak_tick)
        trace = np.vstack([prefix, suffix])
        assert panel.reactions.emotion == Emotion.CALM
        assert np.ptp(trace[:, :4], axis=0).max() > 2.5 and np.ptp(trace[:, 4]) > 7, (mood, np.ptp(trace, axis=0))
        moods[mood.value] = {
            "joint_spans_deg": dict(zip(JOINTS, np.ptp(trace, axis=0))),
            "beak_peak_deg": float(trace[:, 4].max()), "minimum_upright": min(upright_a, upright_b),
        }

    studio.resize(1010, 670)
    screenshot(studio, out / "movimenti-compatto.png")
    assert studio.width() == 1010 and studio.height() == 670
    assert panel.mood_buttons[Emotion.TIRED].isVisible() and panel.readings[-1].isVisible()
    assert panel.slider.mapTo(panel.scroll.viewport(), panel.slider.rect().bottomLeft()).y() < panel.scroll.viewport().height()
    assert studio.twin.data.time == 0.
    return {"renderer": panel.viewport.renderer_name, "documented_limits_deg": dict(zip(JOINTS, EXPECTED_LIMITS.tolist())),
            "manual_probes": probes, "moods": moods}


def verify_vita(studio: Studio) -> dict:
    studio.page_buttons["Vita"].click()
    view = studio.life_panel
    assert not studio.motion_panel.viewport.renderer
    assert view.life is not None and len(view.life.ducks) == 3
    assert view.moods.isEnabled()
    moods = {}
    for index, mood in enumerate(MOODS):
        view.life.reset(0)
        selected = index % 3
        view.focus.setCurrentIndex(view.focus.findData(selected))
        view.play.click()
        assert not view.running
        view.mood_actions[mood].trigger()
        assert view.running and mood.value in view.people.item(selected).text()
        assert all(mood.value not in view.people.item(i).text().split("\n")[-1] for i in range(3) if i != selected)
        duck = view.life.ducks[selected]
        trace, upright = record(duck.twin, view.step, 175)
        assert np.ptp(trace[:, :4], axis=0).max() > 2.5 and np.ptp(trace[:, 4]) > 6, mood
        moods[mood.value] = {
            "actor": selected + 1, "joint_spans_deg": dict(zip(JOINTS, np.ptp(trace, axis=0))),
            "beak_peak_deg": float(trace[:, 4].max()), "minimum_upright": upright,
        }
    view.life.reset(0)
    first_yawn = None
    yawn_peak = -5.
    for _ in range(18 * CONTROL_HZ):
        view.life.step()
        for duck in view.life.ducks:
            if duck.reactions.emotion == Emotion.TIRED and duck.reactions.reason == "riposo dopo la rincorsa":
                if first_yawn is None:
                    first_yawn = float(view.life.world.data.time)
                yawn_peak = max(yawn_peak, angles(duck.twin)[-1])
    assert first_yawn is not None and yawn_peak > 10, (first_yawn, yawn_peak)
    return {"moods": moods, "automatic_yawn_after_chase_s": first_yawn, "automatic_yawn_peak_beak_deg": yawn_peak}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=RUNS / "movimenti-reali")
    out = parser.parse_args().out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    studio = Studio()
    try:
        studio.resize(1340, 850)
        studio.show()
        studio.timer.stop()
        studio.frame_timer.stop()
        QTest.qWait(60)
        report = {"panel": verify_panel(studio, out), "vita": verify_vita(studio), "control_hz": CONTROL_HZ}
        (out / "movimenti.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        print(f"Movimenti reali e Vita verificati. {out}")
    finally:
        studio.close()
        app.processEvents()


if __name__ == "__main__":
    main()
