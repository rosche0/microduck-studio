"""Command the beak servo and measure an unsupported object over time."""

from dataclasses import dataclass
from math import degrees

import mujoco as mj
import numpy as np

from simulation.lift_layout import LIFT_SCENE, OBJECT_GEOM, PADS, SUPPORT_HEIGHT_M
from simulation.policies import CONTROL_HZ
from simulation.twin import Twin


SETTLE_TICKS = 75
CLOSE_TICKS = 30
LIFT_TICKS = 55
END_TICKS = SETTLE_TICKS + 160
MIN_RISE_M = 0.010
MIN_HOLD_S = 1.5
MIN_CONTACT_N = 0.005


@dataclass(frozen=True)
class LiftSample:
    time_s: float
    clearance_m: float
    upper_n: float
    lower_n: float
    opposed: bool
    other_contact: bool
    upright: float
    mouth_deg: float


@dataclass(frozen=True)
class LiftResult:
    passed: bool
    duration_s: float
    peak_clearance_m: float
    final_clearance_m: float
    held_s: float
    min_clearance_during_hold_m: float | None
    min_pad_force_during_hold_n: float | None


class LiftTrial:
    def __init__(self, twin: Twin, *, close_beak: bool = True):
        if twin.scene_name != LIFT_SCENE:
            raise ValueError("Seleziona la scena Presa e sollevamento.")
        self.twin = twin
        self.close_beak = close_beak
        self.rod = twin.model.geom(OBJECT_GEOM).id
        self.pads = tuple(twin.model.geom(name).id for name in PADS)
        self.mouth = int(twin.model.joint("mouth").qposadr[0])
        self.force = np.zeros(6)
        self.tick = 0
        self.phase = "approach"
        self.samples: list[LiftSample] = []
        self.hold_ticks = 0
        self.result: LiftResult | None = None

    def step(self) -> None:
        if self.result is not None:
            return
        age = self.tick - SETTLE_TICKS
        lift_fraction = float(np.clip((age - CLOSE_TICKS) / LIFT_TICKS, 0, 1))
        squeeze = 0.10 * (1 - float(np.clip((age - CLOSE_TICKS) / 90, 0, 1)))
        self.twin.command_mouth(squeeze if self.close_beak and age >= 0 else 1.0)
        self.twin.command(head=(-0.42, 0.80 - 0.92 * lift_fraction, 0.0, 0.0))
        self.twin.step()
        self.tick += 1
        sample = self.measure()
        self.samples.append(sample)
        if age >= CLOSE_TICKS and sample.clearance_m >= MIN_RISE_M and sample.opposed and not sample.other_contact:
            self.hold_ticks += 1
            self.phase = "hold"
        else:
            self.hold_ticks = 0
            self.phase = "lift" if age >= CLOSE_TICKS else "grip" if age >= 0 else "approach"
        if self.tick == END_TICKS:
            self.finish()

    def measure(self) -> LiftSample:
        model, data = self.twin.model, self.twin.data
        radius, half_shaft = model.geom_size[self.rod, :2]
        # A tilted capsule can lose clearance even when its centre is still high.
        lowest = data.geom_xpos[self.rod, 2] - radius - half_shaft * abs(data.geom_xmat[self.rod, 8])
        loads = {pad: 0.0 for pad in self.pads}
        normals = {pad: np.zeros(3) for pad in self.pads}
        other_contact = False
        for index, contact in enumerate(data.contact):
            first, second = contact.geom
            if self.rod not in (first, second):
                continue
            mj.mj_contactForce(model, data, index, self.force)
            normal_force = float(self.force[0])
            if normal_force <= 0:
                continue
            other = first if second == self.rod else second
            if other in loads:
                loads[other] += normal_force
                normals[other] += normal_force * contact.frame[:3] * (1 if second == self.rod else -1)
            else:
                other_contact = True
        upper, lower = (loads[pad] for pad in self.pads)
        a, b = (normals[pad] for pad in self.pads)
        opposed = min(upper, lower) >= MIN_CONTACT_N and float(a @ b) < 0
        return LiftSample(self.tick / CONTROL_HZ, float(lowest - SUPPORT_HEIGHT_M),
                          upper, lower, opposed, other_contact,
                          float(data.xmat[self.twin.trunk, 8]), degrees(data.qpos[self.mouth]))

    def finish(self) -> None:
        self.phase = "done"
        final = self.samples[-1]
        held = self.samples[-self.hold_ticks:] if self.hold_ticks else []
        hold_s = self.hold_ticks / CONTROL_HZ
        self.result = LiftResult(hold_s >= MIN_HOLD_S and min(row.upright for row in held) >= 0.90,
                                 final.time_s, max(row.clearance_m for row in self.samples),
                                 final.clearance_m, hold_s,
                                 min((row.clearance_m for row in held), default=None),
                                 min((min(row.upper_n, row.lower_n) for row in held), default=None))
