"""Verify that cursor motion drives physical head joints through Simula."""

import argparse
import json
from math import degrees
from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from desktop.main import Studio
from models.paths import RUNS


def verify(studio: Studio, out: Path) -> dict:
    view = studio.viewport
    twin = studio.twin
    eye = twin.model.camera("head_camera").id

    def direction() -> np.ndarray:
        # The MJCF camera's +Z axis points toward the physical tip of the beak.
        return twin.data.cam_xmat[eye].reshape(3, 3)[:, 2].copy()

    def sample(x: float, y: float, filename: str) -> tuple[np.ndarray, float, float]:
        bounds = view.picture_rect()
        point = QPointF(bounds.left() + x * bounds.width(), bounds.top() + y * bounds.height()).toPoint()
        QTest.mouseMove(view, point)
        assert view.pointer is not None, "Simula did not receive mouse movement."
        for _ in range(55):
            studio.simulate_step()
        view.render(twin.data)
        QApplication.processEvents()
        assert studio.grab().save(str(out / filename))
        return direction(), float(twin.data.joint("head_yaw").qpos[0]), float(twin.data.joint("head_pitch").qpos[0])

    studio.group_buttons["Simula"].click()
    view.render(twin.data)
    assert not studio.running
    studio.gaze_button.click()
    assert studio.running and view.hasMouseTracking()
    for _ in range(76):
        studio.simulate_step()
    view.render(twin.data)
    neutral = float(twin.data.joint("head_yaw").qpos[0])

    left = sample(.21, .44, "cursore-sinistra.png")
    right = sample(.82, .44, "cursore-destra.png")
    up = sample(.53, .16, "cursore-alto.png")
    down = sample(.53, .75, "cursore-basso.png")
    yaw_span = degrees(abs(right[1] - left[1]))
    pitch_span = degrees(abs(down[2] - up[2]))
    assert yaw_span > 24, (left, right)
    assert pitch_span > 12 and up[0][2] > down[0][2] + .10, (up, down)
    assert twin.data.xmat[twin.trunk, 8] > .94
    assert abs(float(twin.data.joint("head_yaw").qpos[0]) - neutral) > .035

    bounds = view.picture_rect()
    pointer = bounds.center().toPoint()
    QTest.mousePress(view, Qt.MouseButton.RightButton, pos=pointer)
    assert studio.cursor_gaze_available() and view.previous is not None
    assert view.target_under_cursor(twin.eye_position(), twin.data.xmat[twin.trunk].reshape(3, 3)[:, 0]) is None
    QTest.mouseRelease(view, Qt.MouseButton.RightButton, pos=pointer)
    QTest.mouseMove(studio, studio.group_buttons["Simula"].mapTo(studio, studio.group_buttons["Simula"].rect().center()))
    assert view.pointer is None
    for _ in range(105):
        studio.simulate_step()
    settled = degrees(abs(float(twin.data.joint("head_yaw").qpos[0]) - neutral))
    assert settled < 5 and not np.any(studio.gaze.angles), settled
    studio.push_button.click()
    assert studio.motion_trial is not None and not studio.gaze_button.isEnabled() and not view.hasMouseTracking()
    studio.reset()
    studio.gaze_button.click()
    assert not view.hasMouseTracking()
    return {"horizontal_yaw_range_deg": yaw_span, "vertical_pitch_range_deg": pitch_span,
            "return_to_neutral_error_deg": settled, "guard_camera_drag": True, "guard_trial": True,
            "renderer": view.renderer_name}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=RUNS / "cursor-gaze")
    output = parser.parse_args().out.resolve()
    output.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    studio = Studio()
    try:
        studio.resize(1120, 750)
        studio.show()
        studio.timer.stop()
        studio.frame_timer.stop()
        QTest.qWait(70)
        result = verify(studio, output)
        (output / "verification.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, indent=2))
    finally:
        studio.close()
        app.processEvents()


if __name__ == "__main__":
    main()
