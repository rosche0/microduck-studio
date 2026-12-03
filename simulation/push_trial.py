"""Reproduce a lateral force pulse during normal MuJoCo walking."""

from dataclasses import dataclass
from math import acos, atan2, cos, degrees, isfinite, sin

import numpy as np

from simulation.footfalls import Footfalls, alternating_touchdowns
from simulation.policies import CONTROL_HZ
from simulation.twin import FLAT_TRIAL_SCENES, Twin


TARGET_MPS = 0.25
FORCE_N = 2.2
BALANCE_TICKS = 75
WALK_IN_TICKS = 75
PUSH_AT = BALANCE_TICKS + WALK_IN_TICKS
PUSH_TICKS = 8
PUSH_END = PUSH_AT + PUSH_TICKS
PULSE_S = PUSH_TICKS / CONTROL_HZ
END = PUSH_END + 3 * CONTROL_HZ
CONFIRM_TICKS = 20
STABLE_TILT_DEG = 8.0
LOSS_OF_BALANCE_DEG = 45.0
SPEED_ERROR_MPS = 0.045
MIN_ALTERNATING_STEPS = 3


@dataclass(frozen=True)
class PushSample:
    xy_m: tuple[float, float]
    tilt_deg: float
    applied_force_n: float


@dataclass(frozen=True)
class PushResult:
    impulse_ns: float
    before_mps: float
    after_mps: float
    peak_tilt_deg: float
    lateral_excursion_m: float
    recovery_after_pulse_s: float | None
    alternating_steps_after: int
    issues: tuple[str, ...]


class PushTrial:
    def __init__(self, twin: Twin, force_n: float = FORCE_N) -> None:
        if twin.scene_name not in FLAT_TRIAL_SCENES or twin.tick_count or not twin.torque:
            raise ValueError("Avvia la prova dalla HOME con coppia attiva, nella scena Piano o Becco.")
        if not isfinite(force_n) or force_n < 0:
            raise ValueError("La spinta laterale richiede una forza finita e positiva o nulla.")
        self.twin = twin
        self.force_n = force_n
        self.forward = np.zeros(2)
        self.direction = np.zeros(3)
        self.footfalls = Footfalls(twin.model)
        self.samples = [self.read_sample(0.0)]
        self.result: PushResult | None = None

    @property
    def tick(self) -> int:
        return len(self.samples) - 1

    @property
    def phase(self) -> str:
        if self.result is not None:
            return "finished"
        if self.samples[-1].applied_force_n:
            return "push"
        if self.tick <= BALANCE_TICKS:
            return "balance"
        if self.tick <= PUSH_AT:
            return "walk"
        return "recovery"

    def read_sample(self, force_n: float) -> PushSample:
        twin = self.twin
        x, y = twin.data.xpos[twin.trunk, :2]
        upright = float(twin.data.xmat[twin.trunk, 8])
        return PushSample((float(x), float(y)), degrees(acos(max(-1.0, min(1.0, upright)))), force_n)

    def step(self) -> None:
        twin = self.twin
        tick = self.tick
        if self.result is not None:
            raise RuntimeError("Prova di spinta già conclusa.")
        if tick == BALANCE_TICKS:
            twin.command((TARGET_MPS, 0.0, 0.0))
        if tick == PUSH_AT:
            rotation = twin.data.xmat[twin.trunk]
            yaw = atan2(rotation[3], rotation[0])
            self.forward[:] = cos(yaw), sin(yaw)
            self.direction[:] = -self.forward[1], self.forward[0], 0.0
        force = self.force_n if PUSH_AT <= tick < PUSH_END else 0.0
        if force:
            twin.nudge(tuple(force * self.direction))
        else:
            twin.step()
        self.samples.append(self.read_sample(force))
        self.footfalls.sample(twin.model, twin.data, self.tick)
        if self.tick == END:
            self.result = self.evaluate()

    def speed(self, first: int, last: int) -> float:
        displacement = np.subtract(self.samples[last].xy_m, self.samples[first].xy_m)
        return float(displacement @ self.forward * CONTROL_HZ / (last - first))

    def evaluate(self) -> PushResult:
        confirmation = next((tick for tick in range(PUSH_END + CONFIRM_TICKS, END + 1)
                             if max(sample.tilt_deg for sample in self.samples[tick - CONFIRM_TICKS + 1:tick + 1])
                             <= STABLE_TILT_DEG and abs(self.speed(tick - CONFIRM_TICKS, tick) - TARGET_MPS)
                             <= SPEED_ERROR_MPS), None)
        before = self.speed(PUSH_AT - CONTROL_HZ, PUSH_AT)
        after = self.speed(END - CONTROL_HZ, END)
        peak = max(sample.tilt_deg for sample in self.samples[PUSH_AT:])
        final_tilt = max(sample.tilt_deg for sample in self.samples[-CONTROL_HZ:])
        origin = self.samples[PUSH_AT].xy_m
        excursion = max(abs(float(np.subtract(sample.xy_m, origin) @ self.direction[:2]))
                        for sample in self.samples[PUSH_AT:])
        steps = alternating_touchdowns([(tick, side) for tick, side in self.footfalls.events
                                        if END - CONTROL_HZ < tick <= END])
        gates = (
            ("marcia iniziale fuori soglia", abs(before - TARGET_MPS) <= SPEED_ERROR_MPS),
            ("perdita di equilibrio", peak < LOSS_OF_BALANCE_DEG),
            ("recupero assente", confirmation is not None),
            ("equilibrio finale fuori soglia", final_tilt <= STABLE_TILT_DEG),
            ("velocità finale fuori soglia", abs(after - TARGET_MPS) <= SPEED_ERROR_MPS),
            ("appoggi alternati insufficienti", steps >= MIN_ALTERNATING_STEPS),
        )
        return PushResult(sum(sample.applied_force_n for sample in self.samples) / CONTROL_HZ,
                          before, after, peak, excursion,
                          None if confirmation is None else (confirmation - PUSH_END) / CONTROL_HZ,
                          steps, tuple(issue for issue, passed in gates if not passed))
