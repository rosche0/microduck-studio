"""Navigate physical thresholds and recover from seeded lateral pushes."""

from dataclasses import dataclass
from math import atan2, copysign
from random import Random

import numpy as np

from simulation.course_layout import COURSE_SCENE, FINISH_M, LANE_HALF_WIDTH_M, OBSTACLES
from simulation.footfalls import MIN_NORMAL_FORCE_N, Footfalls, alternating_touchdowns
from simulation.getup_trial import BALANCE_TICKS, STAND_CONFIRM_TICKS, GetUpSample, ground_pose
from simulation.policies import CONTROL_HZ
from simulation.twin import Twin


TARGET_MPS = 0.25
MAX_TICKS = 26 * CONTROL_HZ
MIN_ADVANCE_AFTER_RISE_M = 0.22
SETTLE_TICKS = 55
RIGHTING_TIMEOUT_S = 8


@dataclass(frozen=True)
class Push:
    after_m: float
    lateral_force_n: float
    ticks: int


@dataclass(frozen=True)
class AppliedPush:
    at_s: float
    x_m: float
    lateral_force_n: float
    duration_s: float


@dataclass(frozen=True)
class Recovery:
    fall_at_s: float
    standing_at_s: float
    rise_s: float
    standing_x_m: float
    rocking: bool


@dataclass(frozen=True)
class CourseResult:
    seed: int
    duration_s: float
    arrived: bool
    crossed: tuple[str, ...]
    contacted: tuple[str, ...]
    pushes: tuple[AppliedPush, ...]
    falls: int
    recoveries: tuple[Recovery, ...]
    advance_after_rise_m: float | None
    final_speed_mps: float | None
    final_alternating_steps: int
    peak_tilt_deg: float
    issues: tuple[str, ...]


def push_schedule(seed: int) -> tuple[Push, ...]:
    rng = Random(seed)
    return tuple(
        Push(rng.uniform(start, end), rng.choice((-1, 1)) * rng.uniform(low, high), rng.randint(short, long))
        for start, end, low, high, short, long in (
            (0.16, 0.24, 1.10, 1.63, 6, 8),
            (0.71, 0.92, 4.36, 5.07, 8, 8),
            (1.51, 1.59, 1.19, 1.76, 6, 8),
        )
    )


class CourseTrial:
    def __init__(self, twin: Twin, seed: int, *, pushes_enabled: bool = True) -> None:
        if twin.scene_name != COURSE_SCENE or twin.tick_count or not twin.torque or twin.forward_tracker is None:
            raise ValueError("Avvia il percorso dalla HOME con coppia attiva e controllo di marcia.")
        self.twin = twin
        self.seed = seed
        self.schedule = push_schedule(seed) if pushes_enabled else ()
        self.recovery_policy = twin.bank.reference_walk
        twin.bank.session(self.recovery_policy)
        self.obstacle_ids = {twin.model.geom(name).id: name for name, *_ in OBSTACLES}
        self.footfalls = Footfalls(twin.model, self.obstacle_ids)
        self.body_geoms = set(twin.robot_geoms).difference(self.footfalls.feet)
        self.wrench = np.zeros(6)
        self.crossed: list[str] = []
        self.contacted: set[str] = set()
        self.pushes: list[AppliedPush] = []
        self.recoveries: list[Recovery] = []
        self.falls = 0
        self.fall_tick: int | None = None
        self.standing_ticks = 0
        self.rocked = False
        self.resume_tick: int | None = None
        self.push_start_tick = 0
        self.active_push: Push | None = None
        self.settle_until = 0
        self.turning = False
        self.direction = np.zeros(3)
        twin.command_mouth(0.0)
        self.samples = [self.sample(0.0)]
        self.result: CourseResult | None = None

    @property
    def tick(self) -> int:
        return self.twin.tick_count

    @property
    def phase(self) -> str:
        if self.result is not None:
            return "finished"
        if self.samples[-1].applied_force_n:
            return "push"
        if self.fall_tick is not None:
            return "rise"
        if self.tick < BALANCE_TICKS:
            return "balance"
        if self.tick < self.settle_until:
            return "settle"
        if self.turning:
            return "turn"
        if self.resume_tick is not None and self.tick - self.resume_tick <= CONTROL_HZ:
            return "resume"
        return "walk"

    def sample(self, force_n: float) -> GetUpSample:
        total = self.footfalls.sample(self.twin.model, self.twin.data, self.tick)
        for surface, load in self.footfalls.surface_loads.items():
            if surface in self.obstacle_ids and load >= MIN_NORMAL_FORCE_N:
                self.contacted.add(self.obstacle_ids[surface])
        return ground_pose(self.twin, self.footfalls.surfaces, self.body_geoms, self.wrench, force_n, total)

    def steer(self) -> None:
        twin = self.twin
        heading = atan2(twin.data.xmat[twin.trunk, 3], twin.data.xmat[twin.trunk, 0])
        self.turning = abs(heading) > (0.22 if self.turning else 0.43)
        if self.turning:
            twin.command((0.0, 0.0, copysign(0.80, -heading)))
            return
        twin.command((TARGET_MPS, 0.0, 0.0))
        if twin.forward_tracker.origin is None:
            twin.forward_tracker.align((0.0, 0.0), 0.0)
        if self.recoveries and self.resume_tick is None:
            self.resume_tick = self.tick

    def push_force(self) -> float:
        if self.active_push is not None and self.tick >= self.push_start_tick + self.active_push.ticks:
            if abs(self.active_push.lateral_force_n) >= 4.0:
                self.settle_until = self.tick + SETTLE_TICKS
            self.active_push = None
        previous = self.samples[-1]
        if (self.active_push is None and self.fall_tick is None and not self.turning
                and self.tick >= max(BALANCE_TICKS, self.settle_until) and previous.tilt_deg <= 14
                and len(self.pushes) < len(self.schedule)):
            plan = self.schedule[len(self.pushes)]
            if previous.trunk_m[0] >= plan.after_m:
                self.active_push = plan
                self.push_start_tick = self.tick
                self.pushes.append(AppliedPush(self.tick / CONTROL_HZ, previous.trunk_m[0], plan.lateral_force_n,
                                               plan.ticks / CONTROL_HZ))
        return self.active_push.lateral_force_n if self.active_push is not None else 0.0

    def step(self) -> None:
        if self.result is not None:
            raise RuntimeError("Percorso già concluso.")
        force = self.push_force()
        if self.fall_tick is not None:
            self.righting_command(self.tick - self.fall_tick)
        elif self.tick < max(BALANCE_TICKS, self.settle_until):
            self.twin.command()
        else:
            self.steer()
        if force:
            self.direction[:] = 0, copysign(1.0, force), 0
            self.twin.nudge((0.0, force, 0.0))
        else:
            self.twin.step()
        sample = self.sample(abs(force))
        self.samples.append(sample)
        self.update_recovery(sample)
        if self.result is not None:
            return
        x, y, _ = sample.trunk_m
        for name, obstacle_x, height, _ in OBSTACLES[len(self.crossed):]:
            if x < obstacle_x + height + 0.04 or abs(y) > LANE_HALF_WIDTH_M:
                break
            self.crossed.append(name)
        if x >= FINISH_M and abs(y) <= LANE_HALF_WIDTH_M and sample.stable and self.fall_tick is None:
            self.finish(arrived=True)
        elif self.tick >= MAX_TICKS:
            self.finish(issue="traguardo non raggiunto entro 26 s")

    def righting_command(self, elapsed_ticks: int) -> None:
        # Give neutral VelStand the first chance. If it stays on its side, a
        # brief body-relative command uses the same policy and actual joints.
        if self.samples[-1].tilt_deg >= 45 and (80 <= elapsed_ticks < 110 or 160 <= elapsed_ticks < 190):
            lean = self.twin.data.xmat[self.twin.trunk, 7]
            direction = copysign(1.0, -lean)
            self.twin.command((0.07, 0.14 * direction, 0.32 * direction))
            self.rocked = True
        else:
            self.twin.command()

    def update_recovery(self, sample: GetUpSample) -> None:
        if sample.fallen and self.fall_tick is None:
            self.fall_tick = self.tick
            self.falls += 1
            self.standing_ticks = 0
            self.rocked = False
            self.resume_tick = None
            self.twin.command()
            self.twin.policy = self.recovery_policy
        if self.fall_tick is None:
            return
        supported = sample.stable and sample.feet_ground_load_n >= MIN_NORMAL_FORCE_N
        self.standing_ticks = self.standing_ticks + 1 if supported else 0
        if self.standing_ticks >= STAND_CONFIRM_TICKS:
            self.recoveries.append(Recovery(self.fall_tick / CONTROL_HZ, self.tick / CONTROL_HZ,
                                            (self.tick - self.fall_tick) / CONTROL_HZ, sample.trunk_m[0], self.rocked))
            self.fall_tick = None
            self.twin.policy = self.twin.gait
        elif self.tick - self.fall_tick >= RIGHTING_TIMEOUT_S * CONTROL_HZ:
            self.finish(issue=f"rialzata non confermata entro {RIGHTING_TIMEOUT_S} s")

    def finish(self, *, arrived: bool = False, issue: str | None = None) -> None:
        x = self.samples[-1].trunk_m[0]
        advance = x - self.recoveries[-1].standing_x_m if self.recoveries else None
        final_speed = x - self.samples[-CONTROL_HZ - 1].trunk_m[0] if self.tick >= CONTROL_HZ else None
        final_steps = alternating_touchdowns([(tick, side) for tick, side in self.footfalls.events
                                               if tick > self.tick - CONTROL_HZ])
        issues = [issue] if issue else []
        if arrived and len(self.crossed) != len(OBSTACLES):
            issues.append("passaggio di tutte le soglie non confermato")
        if arrived and self.recoveries and (advance < MIN_ADVANCE_AFTER_RISE_M or final_steps < 2):
            issues.append("marcia dopo la rialzata troppo breve")
        self.twin.policy = self.twin.gait
        self.twin.command()
        self.result = CourseResult(self.seed, self.tick / CONTROL_HZ, arrived, tuple(self.crossed),
                                   tuple(name for name, *_ in OBSTACLES if name in self.contacted),
                                   tuple(self.pushes), self.falls, tuple(self.recoveries), advance, final_speed,
                                   final_steps, max(sample.tilt_deg for sample in self.samples), tuple(issues))
