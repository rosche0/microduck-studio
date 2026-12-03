"""Forward speed and heading feedback for VelStand on the Studio flat scenes."""

from math import cos, pi, sin, tau

import numpy as np

from simulation.course_layout import COURSE_SCENE
from simulation.policies import CONTROL_HZ
from simulation.terrain_layout import TERRAIN_SCENE


TRACKING_SCENES = {"piano", "becco", COURSE_SCENE, TERRAIN_SCENE}
MIN_SPEED_MPS = 0.10
MAX_SPEED_MPS = 0.30
MAX_POLICY_FORWARD_MPS = 0.60
MAX_POLICY_LATERAL_MPS = 0.11
MAX_POLICY_YAW_RAD_S = 0.95
MIN_UPRIGHT = 0.92


class ForwardTracker:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.origin = None
        self.yaw = 0.0
        self.direction = np.zeros(2)
        self.normal = np.zeros(2)
        self.request = 0.0
        self.speed = 0.0
        self.integral = 0.0

    @staticmethod
    def accepts(twist: np.ndarray) -> bool:
        return MIN_SPEED_MPS <= twist[0] <= MAX_SPEED_MPS and twist[1] == twist[2] == 0

    def align(self, xy, yaw: float) -> None:
        self.origin = np.array(xy, dtype=float)
        self.yaw = yaw
        self.direction[:] = cos(yaw), sin(yaw)
        self.normal[:] = -self.direction[1], self.direction[0]

    def update(self, twist: np.ndarray, xy: np.ndarray, world_velocity: np.ndarray,
               yaw: float, yaw_rate: float, upright: float) -> np.ndarray:
        if not self.accepts(twist):
            self.reset()
            return twist
        if upright < MIN_UPRIGHT:
            self.reset()
            return np.zeros_like(twist)
        target = float(twist[0])
        if self.origin is None:
            self.align(xy, yaw)
        if target != self.request:
            self.request = target
            self.speed = target
            self.integral = 0.0

        measured_speed = self.direction @ world_velocity
        self.speed += 0.10 * (measured_speed - self.speed)
        error = target - self.speed
        self.integral = float(np.clip(self.integral + 0.9 * error / CONTROL_HZ, -0.12, 0.12))
        feedforward = np.interp(target, [MIN_SPEED_MPS, 0.15, 0.25, MAX_SPEED_MPS],
                                [0.27, 0.333, 0.508, 0.595])
        forward = np.clip(feedforward + 0.8 * error + self.integral, 0.20, MAX_POLICY_FORWARD_MPS)

        cross_track = self.normal @ (xy - self.origin)
        heading_error = (self.yaw - yaw + pi) % tau - pi
        # VelStand drifts as its forward input increases. The bias comes from flat-scene calibration.
        bias = 0.32 * max(0.0, (forward - 0.35) / 0.20)
        lateral = np.clip(-0.7 * cross_track, -MAX_POLICY_LATERAL_MPS, MAX_POLICY_LATERAL_MPS)
        turn = np.clip(4.6 * heading_error + bias - 4.0 * cross_track - 0.17 * yaw_rate,
                       -MAX_POLICY_YAW_RAD_S, MAX_POLICY_YAW_RAD_S)
        return np.array([forward, lateral, turn])
