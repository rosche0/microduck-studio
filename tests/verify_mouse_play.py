"""Use the native mouse controls and measure their effect on the twin."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from desktop.emotions import GENTLE_PUSH_N, GENTLE_PUSH_TICKS
from desktop.main import Studio
from models.paths import RUNS
from simulation.expressions import Emotion
from simulation.policies import CONTROL_HZ
from tests.verify_emotions_desktop import relative_head


LEFT = Qt.MouseButton.LeftButton


def await_condition(condition, timeout: float = 6.0) -> None:
    limit = perf_counter() + timeout
    while not condition():
        assert perf_counter() < limit
        QTest.qWait(8)


def duck_pixel(view) -> QPoint:
    bounds = view.picture_rect()
    centre = bounds.center().toPoint()
    for y in range(-25, 100, 8):
        for x in range(-45, 50, 8):
            point = centre + QPoint(x, y)
            if view.hits_robot(QPointF(point)):
                return point
    raise AssertionError("Nessuna mesh visibile nell'area del paperotto.")


def drag(view, offset=QPoint(64, 0), *, position=None) -> None:
    point = duck_pixel(view) if position is None else position
    QTest.mousePress(view, LEFT, pos=point)
    QTest.mouseMove(view, pos=point + offset)
    QTest.mouseRelease(view, LEFT, pos=point + offset)


def verify(studio: Studio, out: Path) -> dict:
    studio.resize(1200, 800)
    studio.show()
    studio.group_buttons["Simula"].click()
    view, reaction = studio.viewport, studio.emotions
    await_condition(lambda: view.rendered_data is not None)
    background = view.picture_rect().topLeft().toPoint() + QPoint(8, 8)
    assert not view.hits_robot(QPointF(background))
    QTest.mouseClick(view, LEFT, pos=duck_pixel(view))
    assert reaction.reactions.emotion == Emotion.CALM and not studio.running
    studio.mouse_game.click()
    assert "accarezzarlo" in studio.viewport_hint.text()
    before_camera = view.camera.azimuth
    drag(view, QPoint(27, 0), position=background)
    assert reaction.reactions.emotion == Emotion.CALM and view.camera.azimuth != before_camera
    studio.recenter_camera()
    QTest.qWait(90)

    reference = relative_head(studio)
    QTest.mouseClick(view, LEFT, pos=duck_pixel(view))
    assert studio.running and studio.emotions.status.text() == "Contento · carezza"
    measures = []
    start = studio.twin.data.time
    while studio.twin.data.time - start < 1.75:
        QTest.qWait(16)
        rotation = reference.T @ relative_head(studio)
        measures.append((float(np.degrees(np.arccos(np.clip((rotation.trace() - 1) / 2, -1, 1)))),
                         float(np.degrees(studio.twin.data.joint("mouth").qpos[0]))))
        if not (out / "carezza.png").exists() and studio.twin.data.time - start >= .37:
            assert studio.grab().save(str(out / "carezza.png"))
    head_degrees = max(row[0] for row in measures)
    mouth_degrees = float(np.ptp([row[1] for row in measures]))
    assert head_degrees > 7 and mouth_degrees > 12

    studio.reset()
    QTest.qWait(90)
    first_position = studio.twin.data.xpos[studio.twin.trunk].copy()
    raw_nudge = studio.twin.nudge
    forces, steps = [], []

    def measured_nudge(force):
        forces.append(force)
        raw_nudge(force)
        steps.append(studio.twin.data.xpos[studio.twin.trunk].copy())

    studio.twin.nudge = measured_nudge
    forward = np.array(view.renderer.scene.camera[0].forward, dtype=float)
    expected_right = np.cross(forward, (0.0, 0.0, 1.0))
    expected_right /= np.linalg.norm(expected_right)
    drag(view)
    await_condition(lambda: reaction.reactions.emotion == Emotion.SCARED)
    assert studio.emotions.status.text() == "Spaventato · spinta"
    assert studio.grab().save(str(out / "spinta.png"))
    await_condition(lambda: len(forces) == GENTLE_PUSH_TICKS and reaction.push_ticks == 0)
    np.testing.assert_allclose(np.asarray(forces), np.tile(GENTLE_PUSH_N * expected_right, (8, 1)), atol=1e-7)
    displacement_m = float(np.dot(steps[-1] - first_position, expected_right))
    assert displacement_m > .002 and not studio.twin.data.xfrc_applied.any()
    QTest.qWait(900)
    drag(view, QPoint(-64, 0))
    await_condition(lambda: reaction.reactions.emotion == Emotion.OFFENDED and reaction.push_ticks == 0)
    assert studio.emotions.status.text() == "Offeso · spinte ravvicinate"
    assert np.dot(forces[-1], forces[0]) < -1
    assert studio.grab().save(str(out / "offeso.png"))

    studio.group_buttons["Progetto"].click()
    assert view.mouse_play is None
    studio.group_buttons["Simula"].click()
    assert view.mouse_play is not None
    studio.push_button.click()
    assert view.mouse_play is None and not studio.mouse_game.isEnabled()
    studio.reset()
    studio.cut_torque()
    assert view.mouse_play is None and not studio.mouse_game.isEnabled()
    studio.reset()
    studio.resize(1010, 670)
    QTest.qWait(90)
    assert studio.width() == 1010 and studio.mouse_game.isVisible() and studio.viewport_hint.isVisible()
    viewport_bottom = view.mapTo(studio, QPoint(0, view.height())).y()
    assert viewport_bottom <= studio.mouse_game.mapTo(studio, QPoint(0, 0)).y()
    assert studio.grab().save(str(out / "finestra-compatta.png"))
    return {"renderer": view.renderer_name, "click_background_ignored": True, "orbit_on_background": True,
            "head_degree_max": head_degrees, "beak_range_deg": mouth_degrees,
            "push_steps": GENTLE_PUSH_TICKS, "push_impulse_ns": GENTLE_PUSH_N * GENTLE_PUSH_TICKS / CONTROL_HZ,
            "displacement_during_push_m": displacement_m, "opposite_drag": True, "repeat_emotion": "Offeso",
            "trial_protected": True, "torque_cut_protected": True, "compact_width_px": studio.width()}


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=RUNS / "mouse-play")
    out = cli.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    studio = Studio()
    try:
        report = verify(studio, out)
        (out / "verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2))
    finally:
        studio.close()
        app.processEvents()


if __name__ == "__main__":
    main()
