"""Time-based reactions and expressive joint movements on the simulation clock."""

from dataclasses import dataclass
from enum import StrEnum
from math import degrees, radians

from simulation.policies import CONTROL_HZ


class Emotion(StrEnum):
    CALM = "Neutro"
    OFFENDED = "Offeso"
    HAPPY = "Contento"
    SCARED = "Spaventato"
    CURIOUS = "Curioso"
    TIRED = "Stanco"
    BORED = "Annoiato"


IDLE_TICKS = 18 * CONTROL_HZ
# Pollen's idle spell starts after 2 seconds and allows yawns 45 seconds later.
YAWN_IDLE_TICKS = (2 + 45) * CONTROL_HZ
REPEAT_PUSH_TICKS = 10 * CONTROL_HZ
PUSH_REACTION_N = 0.5
HARD_PUSH_N = 3.2
HEAD_JOINTS = ("neck_pitch", "head_pitch", "head_yaw", "head_roll")
MOODS = (Emotion.HAPPY, Emotion.SCARED, Emotion.CURIOUS, Emotion.TIRED)

# Time in seconds, head offsets in degrees and beak opening relative to closed.
HOME = (0, 0, 0, 0, 0)
# robotd idle yawn: -0.15 rad pitch and 60% of the 35° beak travel.
YAWN = (0, degrees(-.15), 0, 0, 21)
GESTURES = {
    Emotion.OFFENDED: (
        (0.0, HOME), (.28, (1, 3, -23, -5, 12)), (.72, (0, -4, -41, -8, 0)),
        (1.55, (0, -4, -39, -8, 0)), (2.18, (0, 2, -24, -4, 7)), (2.90, HOME),
    ),
    Emotion.HAPPY: (
        # Reduced-amplitude head and beak channels from Pollen's laugh.
        (0.0, HOME), (.32, (0, -24, 13, 0, 0)), (.60, (0, -24, 2, 0, 27)),
        (.92, (0, -24, -14, 0, 0)), (1.17, (0, -24, 4, 0, 26)),
        (1.32, (0, -24, 14, 0, 3)), (1.55, (0, -24, 3, 0, 26)),
        (1.80, (0, -24, -13, 0, 0)), (2.06, (0, -24, -2, 0, 18)),
        (2.30, (0, -24, 14, 0, 0)), (2.55, (0, -19, 1, 0, 10)), (2.90, HOME),
    ),
    Emotion.SCARED: (
        (0.0, HOME), (.22, (-5, -17, 0, 0, 34)), (.55, (-4, -13, 14, -4, 26)),
        (.91, (-4, -10, -15, 5, 18)), (1.28, (-2, -8, 6, -2, 12)), (2.14, HOME),
    ),
    Emotion.CURIOUS: (
        # The two sideways tilts and openings from Pollen's curious gesture.
        (0.0, HOME), (.40, HOME), (.74, (0, 0, 0, 13, 0)),
        (.85, (0, 0, 0, 13, 20)), (1.02, (0, 0, 0, 13, 0)),
        (1.38, (0, 0, 0, -16, 0)), (1.49, (0, 0, 0, -16, 23)),
        (1.66, (0, 0, 0, -16, 0)), (2.10, (0, 0, 0, -16, 0)), (2.90, HOME),
    ),
    Emotion.TIRED: (
        (0.0, HOME), (1.20, YAWN), (2.10, YAWN), (3.0, HOME),
    ),
    Emotion.BORED: (
        (0.0, HOME), (.9, (4, 10, -3, -6, 2)), (1.65, (5, 14, -5, -6, 20)),
        (2.36, (4, 12, 0, 3, 3)), (3.58, (4, 11, 0, -5, 0)), (4.55, HOME),
    ),
}


@dataclass(frozen=True)
class Expression:
    head_rad: tuple[float, float, float, float]
    beak_rad_from_closed: float
    beak_blend: float


class Reactions:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.emotion = Emotion.CALM
        self.reason = ""
        self.tick = self.idle_ticks = self.gesture_ticks = 0
        self.last_push_tick = -REPEAT_PUSH_TICKS - 1
        self.pushing = self.fallen = False

    def activity(self) -> None:
        self.idle_ticks = 0
        if self.emotion in (Emotion.BORED, Emotion.TIRED):
            self.set_emotion(Emotion.CALM, "")

    def set_emotion(self, emotion: Emotion, reason: str) -> None:
        self.emotion, self.reason = emotion, reason
        self.gesture_ticks = 0

    def interact(self, emotion: Emotion, reason: str) -> None:
        self.activity()
        if not self.fallen:
            self.set_emotion(emotion, reason)

    def observe(self, *, force_n: float, fallen: bool, steady: bool, idle: bool, animate: bool) -> None:
        self.tick += 1
        if animate and self.emotion != Emotion.CALM:
            self.gesture_ticks += 1
            if self.emotion != Emotion.BORED and self.age_s >= GESTURES[self.emotion][-1][0]:
                self.set_emotion(Emotion.CALM, "")

        pushing = force_n >= PUSH_REACTION_N
        if pushing and not self.pushing:
            recent = self.tick - self.last_push_tick <= REPEAT_PUSH_TICKS
            self.last_push_tick = self.tick
            if not self.fallen and not fallen:
                if recent and steady and force_n < HARD_PUSH_N:
                    self.interact(Emotion.OFFENDED, "spinte ravvicinate")
                else:
                    self.interact(Emotion.SCARED, "spinta")
        self.pushing = pushing

        if fallen and not self.fallen:
            self.set_emotion(Emotion.SCARED, "caduta")
        self.fallen = fallen or (self.fallen and not steady)
        if idle and not self.fallen and not pushing:
            self.idle_ticks += 1
        else:
            self.idle_ticks = 0
        if self.idle_ticks == YAWN_IDLE_TICKS and idle and animate and self.emotion in (Emotion.BORED, Emotion.CALM):
            self.set_emotion(Emotion.TIRED, "riposo prolungato")
        elif self.emotion == Emotion.CALM and self.idle_ticks >= IDLE_TICKS:
            self.set_emotion(Emotion.BORED, "nessuna interazione")

    @property
    def age_s(self) -> float:
        return self.gesture_ticks / CONTROL_HZ

    def pose(self) -> Expression | None:
        if self.emotion == Emotion.CALM or self.fallen:
            return None
        frames = GESTURES[self.emotion]
        age = self.age_s % 8.0 if self.emotion == Emotion.BORED else self.age_s
        if age >= frames[-1][0]:
            return None
        for (start, first), (end, last) in zip(frames, frames[1:]):
            if age < end:
                fraction = (age - start) / (end - start)
                ease = fraction * fraction * (3 - 2 * fraction)
                neck, pitch, yaw, roll, beak = (radians(a + (b - a) * ease) for a, b in zip(first, last))
                blend = min(1.0, age / .16, (frames[-1][0] - age) / .30)
                return Expression((neck, pitch, yaw, roll), beak, blend)
        return None
