"""Aim the real head joints with finite speed and within a stable pose envelope."""

from math import atan2, exp, hypot

import numpy as np

from simulation.policies import CONTROL_HZ


class Gaze:
    def __init__(self) -> None:
        self.angles = np.zeros(2)

    def clear(self) -> None:
        self.angles.fill(0)

    def step(self, twin, point: np.ndarray | None) -> tuple[float, float] | None:
        if point is None and not np.any(self.angles):
            return None
        trunk = twin.data.xmat[twin.trunk].reshape(3, 3)
        desired_pitch, desired_yaw = 0., 0.
        if point is not None and trunk[2, 2] > .91:
            front, left, height = trunk.T @ (point - twin.eye_position())
            walking = np.linalg.norm(twin.twist) > .05
            pitch_limit, yaw_limit = (.23, .42) if walking else (.42, .84)
            desired_pitch = np.clip(-atan2(height, max(.035, hypot(front, left))), -pitch_limit, pitch_limit)
            desired_yaw = np.clip(atan2(left, max(.014, front)), -yaw_limit, yaw_limit)
        alpha = 1 - exp(-1 / (CONTROL_HZ * (.13 if point is not None else .22)))
        self.angles += alpha * (np.asarray((desired_pitch, desired_yaw)) - self.angles)
        if point is None and np.max(np.abs(self.angles)) < .002:
            self.clear()
            return None
        return float(self.angles[0]), float(self.angles[1])
