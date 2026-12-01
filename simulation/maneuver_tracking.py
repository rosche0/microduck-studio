"""Track low-speed planar maneuvers with the pinned VelStand policy."""

from math import cos, pi, sin, tau

import numpy as np

from simulation.forward_tracking import MIN_UPRIGHT
from simulation.policies import CONTROL_HZ


MAX_POLICY_TWIST = np.array([0.65, 0.80, 2.20])


class ManeuverTracker:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.position = None
        self.yaw = 0.0
        self.speed = np.zeros(3)
        self.axes = None

    @staticmethod
    def accepts(twist: np.ndarray) -> bool:
        vx, vy, yaw_rate = twist
        return bool(
            (-0.20 <= vx <= -0.10 and vy == yaw_rate == 0)
            or (vx == yaw_rate == 0 and 0.06 <= abs(vy) <= 0.10)
            or (vx == vy == 0 and 0.45 <= abs(yaw_rate) <= 1.0)
            or (0.12 <= vx <= 0.20 and vy == 0 and 0.25 <= abs(yaw_rate) <= 0.45)
        )

    @staticmethod
    def feedforward(twist: np.ndarray) -> np.ndarray:
        vx, vy, yaw_rate = twist
        if vx < 0:
            return np.array([vx - (0.17 + 0.9 * abs(vx)), 0.014, -0.10])
        if vy:
            lateral = np.copysign(0.30 + 2.25 * abs(vy), vy)
            return np.array([-0.10, lateral, 0.24 if vy > 0 else -0.39])
        if vx:
            turn = 1.45 * yaw_rate + 0.18 if yaw_rate > 0 else 1.25 * yaw_rate
            return np.array([0.11 + 1.8 * vx, 0.03 if yaw_rate > 0 else -0.04, turn])
        rate = abs(yaw_rate)
        magnitudes = [1.34, 1.40, 1.70, 2.10] if yaw_rate > 0 else [1.09, 1.23, 1.69, 2.15]
        turn = np.interp(rate, [0.45, 0.60, 0.80, 1.0], magnitudes)
        return np.array([-0.045, 0.0, np.copysign(turn, yaw_rate)])

    def update(self, twist: np.ndarray, xy: np.ndarray, world_velocity: np.ndarray,
               yaw: float, yaw_rate: float, upright: float) -> np.ndarray:
        if not self.accepts(twist):
            self.reset()
            return twist
        if upright < MIN_UPRIGHT:
            self.reset()
            return np.zeros_like(twist)
        axes = tuple(np.sign(twist))
        if self.axes != axes:
            self.axes = axes
            self.position = xy.copy()
            self.yaw = yaw
            self.speed = twist.copy()

        # Integrate the commanded body-frame velocity on its intended arc.
        next_heading = self.yaw + twist[2] / (2 * CONTROL_HZ)
        plan = np.array([[cos(next_heading), -sin(next_heading)], [sin(next_heading), cos(next_heading)]])
        self.position += (plan @ twist[:2]) / CONTROL_HZ
        self.yaw += twist[2] / CONTROL_HZ
        body = np.array([[cos(yaw), sin(yaw)], [-sin(yaw), cos(yaw)]])
        measured = np.r_[body @ world_velocity, yaw_rate]
        self.speed += 0.12 * (measured - self.speed)
        error = twist - self.speed
        displacement_error = np.clip(body @ (self.position - xy), -0.22, 0.22)
        heading_error = np.clip((self.yaw - yaw + pi) % tau - pi, -0.65, 0.65)
        correction = np.array([0.9, 2.2, 0.92]) * error
        correction += np.array([0.7, 1.85, 1.65]) * np.r_[displacement_error, heading_error]
        return np.clip(self.feedforward(twist) + correction, -MAX_POLICY_TWIST, MAX_POLICY_TWIST)
