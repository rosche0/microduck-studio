"""Local autonomous decisions over the measured state of the shared scene."""

from collections import deque
from dataclasses import dataclass
from enum import StrEnum
from math import atan2, cos, pi, radians, sin, tau

import numpy as np

from simulation.duck_world import ARENA_RADIUS_M, DuckWorld
from simulation.expressions import Emotion, Expression, Reactions
from simulation.gaze import Gaze
from simulation.jaw import MOUTH_RANGE
from simulation.policies import CONTROL_HZ, PolicyBank


class Action(StrEnum):
    REST = "Si riposa"
    EXPLORE = "Esplora"
    WATCH = "Osserva"
    APPROACH = "Si avvicina"
    GREET = "Saluta"
    REPLY = "Risponde"
    YIELD = "Fa spazio"
    RISE = "Si rialza"


STOP = (0., 0., 0.)
FACING = radians(105)
COMFORT_DISTANCE_M = .255
MEETING_DISTANCE_M = .49


def wrapped(angle: float) -> float:
    return (angle + pi) % tau - pi


@dataclass(frozen=True)
class Neighbor:
    index: int
    position: np.ndarray
    eye: np.ndarray
    distance: float
    bearing: float
    visible: bool
    beak_opening: float


@dataclass(frozen=True)
class Greeting:
    tick: int
    action: Action
    sender: int
    receiver: int
    distance_m: float
    beak_open_deg: float
    in_reply_to: int | None


class DuckBehavior:
    def __init__(self, number: int, twin, seed: np.random.SeedSequence) -> None:
        self.number = number
        self.twin = twin
        self.rng = np.random.default_rng(seed)
        self.walk_speed = float(self.rng.uniform(.145, .179))
        self.patience = float(self.rng.uniform(.38, 1.47))
        self.attentive_after = float(self.rng.uniform(1.24, 1.92))
        self.reactions = Reactions()
        self.gaze = Gaze()
        self.action = Action.REST
        self.target: np.ndarray | None = None
        self.look: np.ndarray | None = None
        self.partner: int | None = None
        self.candidate: int | None = None
        self.watching_since = 0.
        self.busy_until = 0.
        self.social_pause_until = 0.
        self.pause_until = float(self.rng.uniform(1.7, 2.25))
        self.roam_until = 0.
        self.next_scan = 1.1
        self.avoid_until = 0.
        self.avoiding: int | None = None
        self.last_meetings: dict[int, float] = {}
        self.heard: dict[int, int] = {}
        self.answer_to: int | None = None
        self.announced = False

    @property
    def position(self) -> np.ndarray:
        return self.twin.data.xpos[self.twin.trunk, :2]

    @property
    def heading(self) -> float:
        rotation = self.twin.data.xmat[self.twin.trunk]
        return atan2(rotation[3], rotation[0])

    @property
    def mouth_opening(self) -> float:
        return self.twin.data.joint(self.twin.qualified("mouth")).qpos[0] - MOUTH_RANGE[0]

    def travel(self, target: np.ndarray, *, speed: float | None = None) -> tuple[float, float, float]:
        dx, dy = target - self.position
        error = wrapped(atan2(dy, dx) - self.heading)
        if abs(error) > .27:
            return 0., 0., float(np.copysign(min(.87, max(.48, 1.22 * abs(error))), error))
        forward = self.walk_speed if speed is None else speed
        turn = float(np.copysign(.28, error)) if abs(error) > .12 else 0.
        return forward, 0., turn

    def signal(self, action: Action, neighbor: Neighbor, now: float, answer_to: int | None = None) -> None:
        self.action = action
        self.partner = neighbor.index
        self.answer_to = answer_to
        self.announced = False
        self.busy_until = now + 2.30
        self.social_pause_until = self.busy_until + float(self.rng.uniform(.70, 1.60))
        self.last_meetings[neighbor.index] = now
        self.look = neighbor.eye
        self.reactions.interact(Emotion.HAPPY, "saluto" if action == Action.GREET else "risposta al saluto")

    def explore(self, now: float) -> tuple[float, float, float]:
        if self.target is not None and (np.linalg.norm(self.target - self.position) < .14 or now >= self.roam_until):
            self.target = None
            self.pause_until = now + float(self.rng.uniform(1.18, 2.60))
            self.next_scan = now
        if self.target is None and now < self.pause_until:
            self.action = Action.REST
            if now >= self.next_scan:
                heading = self.heading + float(self.rng.uniform(-.75, .75))
                eye = self.twin.eye_position()
                self.look = eye + [.36 * cos(heading), .36 * sin(heading), float(self.rng.uniform(-.09, .04))]
                self.next_scan = now + float(self.rng.uniform(.52, 1.26))
                if self.reactions.emotion == Emotion.CALM and now > 1.5:
                    self.reactions.interact(Emotion.CURIOUS, "esplora con lo sguardo")
            return STOP
        if self.target is None:
            angle = self.heading + float(self.rng.uniform(-1.26, 1.26))
            distance = float(self.rng.uniform(.43, .69))
            proposed = self.position + distance * np.array([cos(angle), sin(angle)])
            self.target = proposed if np.linalg.norm(proposed) <= ARENA_RADIUS_M else -.38 * self.position
            self.roam_until = now + 5.2
        self.action = Action.EXPLORE
        self.look = np.r_[self.target, .17]
        return self.travel(self.target)

    def decide(self, now: float, neighbors: tuple[Neighbor, ...], signals: deque[Greeting]) -> None:
        actor = self.twin
        if actor.data.xmat[actor.trunk, 8] < .79:
            self.action = Action.RISE
            self.look = self.target = None
            self.busy_until = now
            actor.command(STOP)
            return
        if self.action == Action.RISE:
            self.pause_until = now + .7
            self.candidate = None
        actor.command(self.choose(now, neighbors, signals))

    def choose(self, now: float, neighbors: tuple[Neighbor, ...], signals: deque[Greeting]) -> tuple[float, float, float]:
        nearby = {peer.index: peer for peer in neighbors}
        closest = min(neighbors, key=lambda peer: peer.distance, default=None)
        if closest and closest.distance < COMFORT_DISTANCE_M:
            self.avoiding = closest.index
            self.avoid_until = now + 1.1
            self.last_meetings[closest.index] = now
            self.busy_until = now
        if now < self.avoid_until and self.avoiding in nearby:
            other = nearby[self.avoiding]
            self.action = Action.YIELD
            self.look = other.eye
            away = self.position - other.position
            if np.linalg.norm(away) < .001:
                away = np.array([cos(self.heading + pi), sin(self.heading + pi)])
            return self.travel(self.position + .45 * away / np.linalg.norm(away), speed=.13)

        # A reply requires an observed greeting and an actual neighbor within hearing range.
        freshness = int((now - 3.1) * CONTROL_HZ)
        for greeting in signals:
            peer = nearby.get(greeting.sender)
            if (greeting.action == Action.GREET and greeting.receiver == self.number
                    and greeting.tick > max(freshness, self.heard.get(greeting.sender, -1))
                    and (self.action != Action.REPLY or self.announced)
                    and peer is not None and peer.distance < .62 and now - greeting.tick / CONTROL_HZ >= .19):
                self.heard[greeting.sender] = greeting.tick
                self.signal(Action.REPLY, peer, now, answer_to=greeting.tick)
                return STOP
        if now < self.busy_until:
            if self.partner in nearby:
                self.look = nearby[self.partner].eye
            return STOP
        if self.action in {Action.GREET, Action.REPLY}:
            self.target = None
            self.pause_until = now + float(self.rng.uniform(.42, .84))
            self.action = Action.REST

        potential = [peer for peer in neighbors if peer.visible and .24 < peer.distance < .83
                     and now - self.last_meetings.get(peer.index, -20.) > 5.7]
        if now >= max(self.attentive_after, self.social_pause_until) and potential:
            peer = next((p for p in potential if p.index == self.candidate), None)
            if peer is None:
                peer = min(potential, key=lambda p: p.distance)
                self.candidate, self.watching_since = peer.index, now
                if self.reactions.emotion == Emotion.CALM:
                    self.reactions.interact(Emotion.CURIOUS, "ha visto un altro paperotto")
            self.look = peer.eye
            self.target = None
            limit = MEETING_DISTANCE_M + (.035 if self.action == Action.WATCH else 0)
            if peer.distance > limit:
                self.action = Action.APPROACH
                return self.travel(peer.position, speed=.13 if peer.distance < .59 else self.walk_speed)
            if self.action != Action.WATCH:
                self.watching_since = now
            self.action = Action.WATCH
            if abs(peer.bearing) > .30:
                return self.travel(peer.position)
            if now - self.watching_since > self.patience and peer.beak_opening < radians(14):
                self.signal(Action.GREET, peer, now)
            return STOP
        self.candidate = None
        return self.explore(now)

    def pose(self, cursor: np.ndarray | None) -> tuple[Expression | None, tuple[float, float] | None]:
        upright = self.twin.data.xmat[self.twin.trunk, 8] > .91
        expression = self.reactions.pose() if upright else None
        if expression is not None and np.linalg.norm(self.twin.twist) > .05:
            _, pitch, yaw, roll = expression.head_rad
            expression = Expression((0, .30 * pitch, .30 * yaw, .30 * roll),
                                    expression.beak_rad_from_closed, expression.beak_blend)
        return expression, self.gaze.step(self.twin, cursor if cursor is not None else self.look)

    def observe(self, force: float) -> None:
        upright = self.twin.data.xmat[self.twin.trunk, 8]
        self.reactions.observe(force_n=force, fallen=upright < .62, steady=upright > .93,
                               idle=self.action == Action.REST and self.look is None, animate=upright > .9)


class Life:
    def __init__(self, count: int, bank: PolicyBank | None = None, *, seed: int = 0) -> None:
        self.world = DuckWorld(count, bank)
        self.reset(seed)

    def reset(self, seed: int) -> None:
        self.world.reset()
        self.seed = seed
        brains = np.random.SeedSequence(seed).spawn(len(self.world.actors))
        self.ducks = tuple(DuckBehavior(i, actor, brain)
                           for i, (actor, brain) in enumerate(zip(self.world.actors, brains, strict=True)))
        self.events: deque[Greeting] = deque(maxlen=128)

    def neighbors(self, duck: DuckBehavior) -> tuple[Neighbor, ...]:
        results = []
        for other in self.ducks:
            if other is duck:
                continue
            dx, dy = other.position - duck.position
            distance = float(np.hypot(dx, dy))
            bearing = wrapped(atan2(dy, dx) - duck.heading)
            visible = abs(bearing) <= FACING and other.twin.data.xmat[other.twin.trunk, 8] > .82
            results.append(Neighbor(other.number, other.position.copy(), other.twin.eye_position().copy(),
                                    distance, bearing, visible, other.mouth_opening))
        return tuple(results)

    def step(self, cursor: np.ndarray | None = None, selected: int | None = None) -> None:
        now = self.world.data.time
        for duck in self.ducks:
            duck.decide(now, self.neighbors(duck), self.events)
        self.world.step(tuple(duck.pose(cursor if duck.number == selected else None) for duck in self.ducks))
        contact = self.world.contact_forces()
        for duck in self.ducks:
            force = max((value for pair, value in contact.items() if duck.number in pair), default=0.)
            duck.observe(force)
            if (duck.action in {Action.GREET, Action.REPLY} and duck.partner is not None and not duck.announced
                    and duck.mouth_opening > radians(9)):
                partner = self.ducks[duck.partner]
                distance = float(np.linalg.norm(partner.position - duck.position))
                if distance < .63:
                    duck.announced = True
                    self.events.append(Greeting(duck.twin.tick_count, duck.action, duck.number, duck.partner,
                                                distance, float(np.degrees(duck.mouth_opening)), duck.answer_to))
