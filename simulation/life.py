"""Local autonomous decisions over the measured state of the shared scene."""

from collections import defaultdict, deque
from dataclasses import dataclass
from enum import StrEnum
from math import atan2, cos, floor, pi, radians, sin, tau

import numpy as np

from simulation.duck_world import ARENA_RADIUS_M, DuckWorld
from simulation.expressions import GESTURES, Emotion, Expression, Reactions
from simulation.gaze import Gaze
from simulation.jaw import MOUTH_RANGE
from simulation.life_traits import (CAST, PRIORITY, TRAITS, VARIANTS, Call, Character, Chase,
                                    PlayEvent, PlayEventKind, Vocalization)
from simulation.policies import CONTROL_HZ, PolicyBank
from simulation.route import Kind, Prop, RAMP_LENGTH


class Action(StrEnum):
    REST = "Si riposa"
    EXPLORE = "Esplora"
    WATCH = "Osserva"
    APPROACH = "Si avvicina"
    GREET = "Saluta"
    REPLY = "Risponde"
    YIELD = "Fa spazio"
    RISE = "Si rialza"
    OBJECT = "Esplora un oggetto"
    DETOUR = "Aggira un ostacolo"
    CROSS = "Attraversa il percorso"
    INVITE = "Invita a giocare"
    CHASE = "Rincorre"
    RUN = "Scappa per gioco"


STOP = (0., 0., 0.)
FACING = radians(105)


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


@dataclass(frozen=True)
class ObjectEvent:
    tick: int
    actor: int
    kind: Kind
    force_n: float
    displaced_m: float


@dataclass
class Visit:
    index: int
    until: float
    starting_ball: np.ndarray
    entrance: np.ndarray | None = None
    exit: np.ndarray | None = None
    crossing: bool = False
    contact_n: float = 0.
    reported: bool = False


class DuckBehavior:
    def __init__(self, number: int, twin, seed: np.random.SeedSequence, bounds: np.ndarray,
                 character: Character) -> None:
        self.number = number
        self.twin = twin
        self.rng = np.random.default_rng(seed)
        self.voice_rng = np.random.default_rng(seed.spawn(1)[0])
        self.character = character
        self.traits = TRAITS[character]
        self.bounds = bounds
        self.walk_speed = float(self.rng.uniform(.145, .179)) * self.traits.pace
        self.patience = float(self.rng.uniform(.38, 1.47)) * self.traits.patience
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
        self.mood_until = 0.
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
        self.visit: Visit | None = None
        self.visited: dict[int, float] = {}
        self.blocks: tuple[np.ndarray, ...] = ()
        self.detour: np.ndarray | None = None
        self.chase: Chase | None = None
        self.chase_goal: np.ndarray | None = None
        self.play_again_at = 0.
        self.invited: dict[int, float] = {}
        self.last_call: Vocalization | None = None
        self.call_variant: dict[Call, int] = {}
        self.voice_started = -1.
        self.next_walk_call = float(self.voice_rng.uniform(.95, 1.65))
        self.next_rest_call = float(self.voice_rng.uniform(4.0, 6.25))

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
        target = self.avoid_blocks(target)
        dx, dy = target - self.position
        error = wrapped(atan2(dy, dx) - self.heading)
        if abs(error) > .27:
            return 0., 0., float(np.copysign(min(.87, max(.48, 1.22 * abs(error))), error))
        forward = self.walk_speed if speed is None else speed
        turn = float(np.copysign(.28, error)) if abs(error) > .12 else 0.
        return forward, 0., turn

    def inside(self, point: np.ndarray) -> bool:
        if np.all(self.bounds == ARENA_RADIUS_M):
            return bool(np.linalg.norm(point) <= ARENA_RADIUS_M)
        return bool(np.all(np.abs(point) <= self.bounds))

    def avoid_blocks(self, target: np.ndarray) -> np.ndarray:
        if self.detour is not None:
            if np.linalg.norm(self.detour - self.position) > .09:
                self.action = Action.DETOUR
                return self.detour
            self.detour = None
        direction = target - self.position
        length = np.linalg.norm(direction)
        if length < .03:
            return target
        direction /= length
        side = np.array([-direction[1], direction[0]])
        for obstacle in self.blocks:
            delta = obstacle - self.position
            ahead, lateral = np.dot(delta, direction), np.dot(delta, side)
            if .02 < ahead < min(.48, length) and abs(lateral) < .16:
                preference = -1 if lateral > .04 else 1 if lateral < -.04 else (-1) ** self.number
                self.detour = obstacle + preference * side * .222 + .065 * direction
                self.action = Action.DETOUR
                return self.detour
        return target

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
            self.target = proposed if self.inside(proposed) else np.clip(-.38 * self.position, -self.bounds, self.bounds)
            self.roam_until = now + 5.2
        self.action = Action.EXPLORE
        self.look = np.r_[self.target, .17]
        return self.travel(self.target)

    def play_motion(self, mate: Neighbor) -> tuple[float, float, float]:
        self.look = mate.eye
        if not self.chase.active:
            self.action = Action.INVITE if self.number == self.chase.owner else Action.WATCH
            return STOP
        if self.number == self.chase.owner:
            self.action = Action.CHASE
            if mate.distance < self.traits.space_m + .085 and abs(mate.bearing) <= .27:
                return STOP
            return self.travel(mate.position, speed=.22 if mate.distance > .53 else .18)

        self.action = Action.RUN
        if self.chase_goal is None or np.linalg.norm(self.chase_goal - self.position) < .14:
            options = []
            for turn in (0., .62, -.62, 1.26, -1.26, pi):
                angle = self.heading + turn
                goal = self.position + .56 * np.array([cos(angle), sin(angle)])
                if self.inside(goal):
                    separation = np.linalg.norm(goal - mate.position)
                    options.append((separation - .16 * abs(turn), goal))
            self.chase_goal = max(options, key=lambda row: row[0])[1] if options else -.38 * self.position
        self.look = np.r_[self.chase_goal, .17]
        return self.travel(self.chase_goal, speed=.18)

    def decide(self, now: float, neighbors: tuple[Neighbor, ...], signals: deque[Greeting],
               props: tuple[Prop, ...], positions: tuple[np.ndarray, ...]) -> None:
        actor = self.twin
        self.blocks = tuple(p for prop, p in zip(props, positions, strict=True) if prop.kind is Kind.BLOCK)
        if actor.data.xmat[actor.trunk, 8] < .79:
            self.action = Action.RISE
            self.look = self.target = None
            self.busy_until = now
            actor.command(STOP)
            return
        if self.action == Action.RISE:
            self.pause_until = now + .7
            self.candidate = None
        if now < self.mood_until and not self.reactions.fallen:
            self.action = Action.REST
            self.look = None
            actor.command(STOP)
            return
        actor.command(self.choose(now, neighbors, signals, props, positions))

    def show_mood(self, emotion: Emotion, reason: str) -> bool:
        if (self.reactions.fallen or self.twin.data.xmat[self.twin.trunk, 8] < .93
                or self.visit is not None or self.chase is not None):
            return False
        self.reactions.interact(emotion, reason)
        self.mood_until = self.twin.data.time + GESTURES[emotion][-1][0]
        return True

    def choose(self, now: float, neighbors: tuple[Neighbor, ...], signals: deque[Greeting],
               props: tuple[Prop, ...], positions: tuple[np.ndarray, ...]) -> tuple[float, float, float]:
        nearby = {peer.index: peer for peer in neighbors}
        closest = min(neighbors, key=lambda peer: peer.distance, default=None)
        if closest and closest.distance < self.traits.space_m:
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

        if self.chase is not None:
            mate = self.chase.peer if self.number == self.chase.owner else self.chase.owner
            if mate in nearby:
                return self.play_motion(nearby[mate])

        # A reply requires an observed greeting and an actual neighbor within hearing range.
        freshness = int((now - 3.1) * CONTROL_HZ)
        for greeting in signals:
            peer = nearby.get(greeting.sender)
            if (greeting.action == Action.GREET and greeting.receiver == self.number
                    and greeting.tick > max(freshness, self.heard.get(greeting.sender, -1))
                    and (self.action != Action.REPLY or self.announced)
                    and peer is not None and peer.distance < .62
                    and now - greeting.tick / CONTROL_HZ >= self.traits.response_s):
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

        if props and now > 1.35:
            course = self.inspect_objects(now, props, positions)
            if course is not None:
                return course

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
            limit = self.traits.hello_distance_m + (.035 if self.action == Action.WATCH else 0)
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

    def inspect_objects(self, now: float, props: tuple[Prop, ...],
                        positions: tuple[np.ndarray, ...]) -> tuple[float, float, float] | None:
        visit = self.visit
        if visit is not None and (now >= visit.until or visit.reported and props[visit.index].kind is Kind.BALL):
            self.visit = visit = None
        if visit is None:
            candidates = []
            for index, (prop, point) in enumerate(zip(props, positions, strict=True)):
                dx, dy = point - self.position
                distance = float(np.hypot(dx, dy))
                if (prop.kind is not Kind.BLOCK and .07 < distance < self.traits.object_range_m
                        and abs(wrapped(atan2(dy, dx) - self.heading)) < FACING
                        and now - self.visited.get(index, -20.) > 8.5):
                    candidates.append((distance, index))
            if not candidates:
                return None
            _, index = min(candidates)
            prop = props[index]
            visit = Visit(index, now + 8.0, positions[index].copy())
            if prop.kind is not Kind.BALL:
                axis = prop.forward
                sign = 1 if np.dot(self.position - prop.xy, axis) < 0 else -1
                run = RAMP_LENGTH / 2 + .12 if prop.kind is Kind.RAMP else .16
                visit.entrance, visit.exit = prop.xy - sign * run * axis, prop.xy + sign * (run + .05) * axis
            self.visit = visit
            self.visited[index] = now
            self.target = None
            self.reactions.interact(Emotion.CURIOUS, "ha visto un oggetto")
        kind = props[visit.index].kind
        position = positions[visit.index]
        self.look = np.r_[position, .035]
        if kind is Kind.BALL:
            self.action = Action.OBJECT
            return self.travel(position, speed=.13)
        if not visit.crossing and np.linalg.norm(self.position - visit.entrance) < .11:
            visit.crossing = True
        if visit.crossing and np.linalg.norm(self.position - visit.exit) < .105:
            self.visit = None
            self.pause_until = now + .5
            return STOP
        self.action = Action.CROSS if visit.crossing else Action.OBJECT
        return self.travel(visit.exit if visit.crossing else visit.entrance, speed=.15)

    def pose(self, cursor: np.ndarray | None) -> tuple[Expression | None, tuple[float, float] | None]:
        upright = self.twin.data.xmat[self.twin.trunk, 8] > .91
        expression = self.reactions.pose() if upright else None
        if expression is not None:
            movement = self.traits.head_motion
            neck, pitch, yaw, roll = expression.head_rad
            if np.linalg.norm(self.twin.twist) > .05:
                neck, movement = 0., .30 * movement
            expression = Expression((movement * neck, movement * pitch, movement * yaw, movement * roll),
                                    expression.beak_rad_from_closed, expression.beak_blend)
        age = self.twin.data.time - self.voice_started
        # Route objects use calibrated walking postures and beak movements.
        crossing_terrain = self.visit is not None and self.visit.entrance is not None
        if (upright and not crossing_terrain and not self.blocks and 0 <= age < .39
                and self.reactions.emotion != Emotion.TIRED):
            pulse = min(1., age / .085, (.39 - age) / .16)
            expression = expression or Expression((0., 0., 0., 0.), 0., 0.)
            expression = Expression(expression.head_rad,
                                    max(expression.beak_rad_from_closed, radians(21) * pulse),
                                    max(expression.beak_blend, pulse))
        gaze = self.gaze.step(self.twin, cursor if cursor is not None else self.look)
        # Downward object tracking can spoil the gait when climbing. Manual tracking retains priority.
        return expression, None if crossing_terrain and cursor is None else gaze

    def observe(self, force: float) -> None:
        upright = self.twin.data.xmat[self.twin.trunk, 8]
        self.reactions.observe(force_n=force, fallen=upright < .62, steady=upright > .93,
                               idle=self.action == Action.REST and self.look is None, animate=upright > .9)


class Life:
    def __init__(self, count: int, bank: PolicyBank | None = None, *, seed: int = 0,
                 props: tuple[Prop, ...] = (), characters: tuple[Character, ...] | None = None) -> None:
        if characters is not None and len(characters) != count:
            raise ValueError("Il numero di caratteri deve corrispondere ai paperotti.")
        self.world = DuckWorld(count, bank, props)
        self.characters = characters if characters is not None else tuple(CAST[i % len(CAST)] for i in range(count))
        self.reset(seed)

    def reset(self, seed: int) -> None:
        self.world.reset()
        self.seed = seed
        brains = np.random.SeedSequence(seed).spawn(len(self.world.actors))
        self.ducks = tuple(DuckBehavior(i, actor, brain, self.world.bounds, character)
                           for i, (actor, brain, character) in
                           enumerate(zip(self.world.actors, brains, self.characters, strict=True)))
        self.events: deque[Greeting] = deque(maxlen=128)
        self.object_events: deque[ObjectEvent] = deque(maxlen=128)
        self.play_events: deque[PlayEvent] = deque(maxlen=128)
        self.vocalizations: deque[Vocalization] = deque(maxlen=256)
        self.frame_calls: list[Vocalization] = []
        self.chases: list[Chase] = []

    def call(self, duck: DuckBehavior, cue: Call, receiver: int | None = None) -> None:
        now = self.world.data.time
        if (cue not in {Call.HELLO, Call.REPLY} and duck.last_call is not None and now - duck.voice_started < .38
                and PRIORITY[duck.last_call.call] >= PRIORITY[cue]):
            return
        last = duck.call_variant.get(cue)
        variant = int(duck.voice_rng.integers(VARIANTS if last is None else VARIANTS - 1))
        if last is not None and variant >= last:
            variant += 1
        duck.call_variant[cue] = variant
        duck.voice_started = now
        event = Vocalization(duck.twin.tick_count, duck.number, cue, duck.traits.voice, variant,
                             duck.traits.volume, receiver)
        duck.last_call = event
        self.vocalizations.append(event)
        self.frame_calls.append(event)

    def cadence(self, duck: DuckBehavior, now: float) -> None:
        if duck.reactions.emotion == Emotion.TIRED:
            return
        if duck.action is Action.REST and now >= duck.next_rest_call:
            duck.next_rest_call = now + float(duck.voice_rng.uniform(5.3, 10.))
            self.call(duck, Call.REST)
        if (now >= duck.next_walk_call and duck.twin.twist[0] > .07
                and np.linalg.norm(duck.twin.data.qvel[duck.twin.root_v:duck.twin.root_v + 2]) > .047):
            duck.next_walk_call = now + float(duck.voice_rng.uniform(*duck.traits.walking_interval_s))
            self.call(duck, Call.PLAY if duck.chase is not None and duck.chase.active else Call.WALK)

    def stop_chase(self, chase: Chase, now: float, *, completed: bool = False) -> None:
        self.chases.remove(chase)
        for number in (chase.owner, chase.peer):
            duck = self.ducks[number]
            duck.chase = duck.chase_goal = None
            duck.pause_until = now + .55
            duck.play_again_at = now + (5.5 if chase.active else 2.4)
            if completed:
                duck.show_mood(Emotion.TIRED, "riposo dopo la rincorsa")

    @staticmethod
    def available_for_play(duck: DuckBehavior, now: float) -> bool:
        return (duck.chase is None and duck.visit is None and
                now >= max(duck.busy_until, duck.play_again_at, duck.mood_until) and
                duck.action not in {Action.YIELD, Action.RISE} and
                duck.twin.data.xmat[duck.twin.trunk, 8] > .89)

    def consider_play(self, now: float, cells: dict[tuple[int, int], list[int]]) -> None:
        tick = self.world.actors[0].tick_count
        for chase in tuple(self.chases):
            owner, peer = self.ducks[chase.owner], self.ducks[chase.peer]
            distance = np.linalg.norm(owner.position - peer.position)
            if (now >= chase.ends_at or distance > 1.12 or
                    min(owner.twin.data.xmat[owner.twin.trunk, 8], peer.twin.data.xmat[peer.twin.trunk, 8]) < .79):
                self.stop_chase(chase, now, completed=chase.active and now >= chase.ends_at)
            elif not chase.active and now >= chase.accepts_at:
                wants_to_play = peer.traits.joins and peer.reactions.emotion is not Emotion.SCARED
                if wants_to_play and .23 <= distance <= .72:
                    chase.active = True
                    self.play_events.append(PlayEvent(tick, owner.number, peer.number, PlayEventKind.CHASE))
                    peer.reactions.interact(Emotion.HAPPY, "ha accettato di giocare")
                else:
                    self.play_events.append(PlayEvent(tick, peer.number, owner.number, PlayEventKind.PASS))
                    self.stop_chase(chase, now)

        recent = {number for exchange in self.events
                  if exchange.action is Action.REPLY and 1.8 <= now - exchange.tick / CONTROL_HZ <= 5.4
                  for number in (exchange.sender, exchange.receiver)}
        for number in sorted(recent):
            owner = self.ducks[number]
            if not owner.traits.invites or not self.available_for_play(owner, now):
                continue
            candidates = []
            for other in self.neighbors(owner, self.nearby(owner, cells)):
                peer = self.ducks[other.index]
                if (not .32 <= other.distance <= .69 or now - owner.invited.get(other.index, -20.) < 13.
                        or not self.available_for_play(peer, now)):
                    continue
                willing = peer.traits.joins and peer.reactions.emotion is not Emotion.SCARED
                candidates.append((not willing, not other.visible, other.distance, other.index))
            if not candidates:
                continue
            _, _, _, chosen = min(candidates)
            peer = self.ducks[chosen]
            owner.invited[chosen] = now
            chase = Chase(owner.number, peer.number, now + .62, now + 7.2)
            self.chases.append(chase)
            owner.chase = peer.chase = chase
            self.play_events.append(PlayEvent(tick, owner.number, peer.number, PlayEventKind.INVITE))
            self.call(owner, Call.INVITE, peer.number)

    @staticmethod
    def nearby(duck: DuckBehavior, cells: dict[tuple[int, int], list[int]]) -> list[int]:
        x, y = map(floor, duck.position)
        return sorted(number for cx in range(x - 1, x + 2) for cy in range(y - 1, y + 2)
                      for number in cells.get((cx, cy), ()))

    def neighbors(self, duck: DuckBehavior, nearby: list[int]) -> tuple[Neighbor, ...]:
        results = []
        for number in nearby:
            other = self.ducks[number]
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
        self.frame_calls.clear()
        cells = defaultdict(list)
        for duck in self.ducks:
            x, y = duck.position
            cells[floor(x), floor(y)].append(duck.number)
        if self.world.actors[0].tick_count % 5 == 0:
            self.consider_play(now, cells)
        props = self.world.props
        positions = tuple(self.world.prop_position(i) for i in range(len(props)))
        for duck in self.ducks:
            duck.decide(now, self.neighbors(duck, self.nearby(duck, cells)), self.events, props, positions)
            self.cadence(duck, now)
        self.world.step(tuple(duck.pose(cursor if duck.number == selected else None) for duck in self.ducks))
        contact = self.world.contact_forces()
        object_contacts = self.world.prop_contacts() if props else {}
        for duck in self.ducks:
            force = max((value for pair, value in contact.items() if duck.number in pair), default=0.)
            before = duck.reactions.emotion
            duck.observe(force)
            if before is not Emotion.SCARED and duck.reactions.emotion is Emotion.SCARED:
                self.call(duck, Call.ALARM)
            visit = duck.visit
            if visit is not None and not visit.reported:
                kind = props[visit.index].kind
                visit.contact_n = max(visit.contact_n, object_contacts.get((duck.number, visit.index), 0.))
                displaced = float(np.linalg.norm(self.world.prop_position(visit.index) - visit.starting_ball))
                if visit.contact_n > .2 and (kind is not Kind.BALL or displaced > .015):
                    visit.reported = True
                    self.object_events.append(ObjectEvent(duck.twin.tick_count, duck.number, kind,
                                                          visit.contact_n, displaced))
                    self.call(duck, Call.OBJECT)
            if (duck.action in {Action.GREET, Action.REPLY} and duck.partner is not None and not duck.announced
                    and duck.mouth_opening > radians(9)):
                partner = self.ducks[duck.partner]
                distance = float(np.linalg.norm(partner.position - duck.position))
                if distance < .63:
                    duck.announced = True
                    self.events.append(Greeting(duck.twin.tick_count, duck.action, duck.number, duck.partner,
                                                distance, float(np.degrees(duck.mouth_opening)), duck.answer_to))
                    cue = Call.HELLO if duck.action is Action.GREET else Call.REPLY
                    self.call(duck, cue, duck.partner)
