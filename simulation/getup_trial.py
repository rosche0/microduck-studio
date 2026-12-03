"""Measure a physical fall, a controller-driven rise and the next walking steps."""

from dataclasses import dataclass
from math import acos, atan2, cos, degrees, isfinite, sin

import mujoco as mj
import numpy as np

from simulation.footfalls import MIN_NORMAL_FORCE_N, Footfalls, alternating_touchdowns
from simulation.policies import CONTROL_HZ
from simulation.twin import FLAT_TRIAL_SCENES, Twin


TARGET_MPS = 0.25
FORCE_N = 4.0
BALANCE_TICKS = 75
APPROACH_TICKS = 75
PUSH_AT = BALANCE_TICKS + APPROACH_TICKS
PUSH_TICKS = 8
PUSH_END = PUSH_AT + PUSH_TICKS
PULSE_S = PUSH_TICKS / CONTROL_HZ
FALL_LIMIT_TICKS = 2 * CONTROL_HZ
RISE_LIMIT_TICKS = 5 * CONTROL_HZ
STAND_CONFIRM_TICKS = 20
WALK_TICKS = 3 * CONTROL_HZ
FALL_TILT_DEG = 60.0
FALL_HEIGHT_M = 0.091
STAND_TILT_DEG = 8.0
STAND_HEIGHT_M = 0.100
SPEED_ERROR_MPS = 0.045
MIN_WALK_DISTANCE_M = 0.50
MIN_ALTERNATING_STEPS = 3


@dataclass(frozen=True)
class GetUpSample:
    trunk_m: tuple[float, float, float]
    tilt_deg: float
    body_ground_load_n: float
    feet_ground_load_n: float
    applied_force_n: float

    @property
    def fallen(self) -> bool:
        return (self.tilt_deg >= FALL_TILT_DEG and self.trunk_m[2] <= FALL_HEIGHT_M
                and self.body_ground_load_n >= MIN_NORMAL_FORCE_N)

    @property
    def stable(self) -> bool:
        return (self.tilt_deg <= STAND_TILT_DEG and self.trunk_m[2] >= STAND_HEIGHT_M
                and self.body_ground_load_n < MIN_NORMAL_FORCE_N)


@dataclass(frozen=True)
class GetUpResult:
    impulse_ns: float
    fall_at_s: float | None
    rise_s: float | None
    stand_at_s: float | None
    lowest_trunk_m: float
    peak_tilt_deg: float
    walked_m: float | None
    final_speed_mps: float | None
    alternating_steps_final_s: int
    issues: tuple[str, ...]


def ground_pose(twin: Twin, surfaces: set[int], body_geoms: set[int], wrench: np.ndarray,
                force_n: float, feet_load_n: float) -> GetUpSample:
    load = 0.0
    for index in range(twin.data.ncon):
        contact = twin.data.contact[index]
        first, second = contact.geom
        other = second if first in surfaces else first if second in surfaces else -1
        if other in body_geoms and contact.efc_address >= 0:
            mj.mj_contactForce(twin.model, twin.data, index, wrench)
            load += wrench[0]
    position = tuple(float(value) for value in twin.data.xpos[twin.trunk])
    upright = float(twin.data.xmat[twin.trunk, 8])
    tilt = degrees(acos(max(-1.0, min(1.0, upright))))
    return GetUpSample(position, tilt, float(load), float(feet_load_n), force_n)


class GetUpTrial:
    def __init__(self, twin: Twin, force_n: float = FORCE_N) -> None:
        if twin.scene_name not in FLAT_TRIAL_SCENES or twin.tick_count or not twin.torque:
            raise ValueError("Avvia la prova dalla HOME con coppia attiva, nella scena Piano o Becco.")
        if not isfinite(force_n) or force_n < 0:
            raise ValueError("La spinta richiede una forza finita e positiva o nulla.")
        self.twin = twin
        self.force_n = force_n
        self.recovery_policy = twin.bank.reference_walk
        twin.bank.session(self.recovery_policy)
        self.direction = np.zeros(3)
        self.forward = np.zeros(2)
        self.footfalls = Footfalls(twin.model)
        self.body_geoms = set(twin.robot_geoms).difference(self.footfalls.feet)
        self.wrench = np.zeros(6)
        self.fall_tick: int | None = None
        self.walk_tick: int | None = None
        self.standing_ticks = 0
        feet_load = self.footfalls.sample(twin.model, twin.data, 0)
        self.samples = [self.read_sample(0.0, feet_load)]
        self.result: GetUpResult | None = None

    @property
    def tick(self) -> int:
        return len(self.samples) - 1

    @property
    def phase(self) -> str:
        if self.result is not None:
            return "finished"
        if self.walk_tick is not None:
            return "resume"
        if self.samples[-1].applied_force_n:
            return "push"
        if self.fall_tick is not None:
            return "rise"
        if self.tick <= BALANCE_TICKS:
            return "balance"
        if self.tick <= PUSH_AT:
            return "walk"
        return "fall"

    def heading(self) -> tuple[float, float]:
        rotation = self.twin.data.xmat[self.twin.trunk]
        yaw = atan2(rotation[3], rotation[0])
        return cos(yaw), sin(yaw)

    def read_sample(self, force_n: float, feet_load_n: float) -> GetUpSample:
        return ground_pose(self.twin, self.footfalls.surfaces, self.body_geoms, self.wrench, force_n, feet_load_n)

    def step(self) -> None:
        if self.result is not None:
            raise RuntimeError("Prova di rialzata già conclusa.")
        twin = self.twin
        tick = self.tick
        if tick == BALANCE_TICKS:
            twin.command((TARGET_MPS, 0.0, 0.0))
        if tick == PUSH_AT:
            x, y = self.heading()
            self.direction[:] = -y, x, 0.0
        if tick == PUSH_END:
            twin.command()
        force = self.force_n if PUSH_AT <= tick < PUSH_END else 0.0
        if force:
            twin.nudge(tuple(force * self.direction))
        else:
            twin.step()
        feet_load = self.footfalls.sample(twin.model, twin.data, tick + 1)
        sample = self.read_sample(force, feet_load)
        self.samples.append(sample)
        self.check_progress(sample)

    def check_progress(self, sample: GetUpSample) -> None:
        if self.walk_tick is not None:
            if sample.fallen:
                self.finish("nuova caduta durante la marcia")
            elif self.tick == self.walk_tick + WALK_TICKS:
                self.finish()
            return
        if self.tick >= PUSH_AT and self.fall_tick is None and sample.fallen:
            self.fall_tick = self.tick
        if self.tick <= PUSH_END:
            return
        if self.fall_tick is None:
            if self.tick >= PUSH_END + FALL_LIMIT_TICKS:
                self.finish("caduta a terra non rilevata")
            return
        if self.twin.policy != self.recovery_policy:
            self.twin.policy = self.recovery_policy
        supported = sample.stable and sample.feet_ground_load_n >= MIN_NORMAL_FORCE_N
        self.standing_ticks = self.standing_ticks + 1 if supported else 0
        if self.standing_ticks == STAND_CONFIRM_TICKS:
            self.walk_tick = self.tick
            self.forward[:] = self.heading()
            self.twin.policy = self.twin.gait
            self.twin.command((TARGET_MPS, 0.0, 0.0))
        elif self.tick - self.fall_tick >= RISE_LIMIT_TICKS:
            self.finish("rialzata non confermata entro 5 s")

    def displacement(self, first: int, last: int) -> float:
        delta = np.subtract(self.samples[last].trunk_m[:2], self.samples[first].trunk_m[:2])
        return float(delta @ self.forward)

    def finish(self, issue: str | None = None) -> None:
        issues = [issue] if issue else []
        walked = speed = None
        steps = 0
        if self.walk_tick is not None:
            walked = self.displacement(self.walk_tick, self.tick)
            if self.tick - self.walk_tick >= CONTROL_HZ:
                speed = self.displacement(self.tick - CONTROL_HZ, self.tick)
                steps = alternating_touchdowns([(tick, side) for tick, side in self.footfalls.events
                                                if self.tick - CONTROL_HZ < tick <= self.tick])
        if not issues:
            gates = (
                ("distanza di ripartenza insufficiente", walked >= MIN_WALK_DISTANCE_M),
                ("velocità finale fuori soglia", abs(speed - TARGET_MPS) <= SPEED_ERROR_MPS),
                ("equilibrio finale fuori soglia", all(sample.stable for sample in self.samples[-CONTROL_HZ:])),
                ("appoggi alternati insufficienti", steps >= MIN_ALTERNATING_STEPS),
            )
            issues.extend(name for name, passed in gates if not passed)
        if issues:
            self.twin.policy = self.twin.gait
            self.twin.command()
        fall_motion = self.samples[PUSH_AT:self.walk_tick + 1] if self.walk_tick is not None else self.samples[PUSH_AT:]
        self.result = GetUpResult(
            sum(sample.applied_force_n for sample in self.samples) / CONTROL_HZ,
            None if self.fall_tick is None else self.fall_tick / CONTROL_HZ,
            None if self.walk_tick is None else (self.walk_tick - self.fall_tick) / CONTROL_HZ,
            None if self.walk_tick is None else self.walk_tick / CONTROL_HZ,
            min(sample.trunk_m[2] for sample in fall_motion),
            max(sample.tilt_deg for sample in fall_motion), walked, speed, steps, tuple(issues),
        )
