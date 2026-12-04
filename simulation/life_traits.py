"""Stable individual traits and the vocal cues used in Vita."""

from dataclasses import dataclass
from enum import StrEnum


class Character(StrEnum):
    CURIOUS = "Curioso"
    PLAYFUL = "Giocherellone"
    SHY = "Timido"


@dataclass(frozen=True)
class Traits:
    space_m: float
    hello_distance_m: float
    response_s: float
    patience: float
    pace: float
    object_range_m: float
    walking_interval_s: tuple[float, float]
    head_motion: float
    voice: str
    volume: float
    invites: bool
    joins: bool


TRAITS = {
    Character.CURIOUS: Traits(.255, .49, .19, 1., 1., .65, (2.35, 3.65), 1.0, "curious", .53, False, True),
    Character.PLAYFUL: Traits(.25, .48, .21, .87, 1.06, .60, (1.45, 2.45), 1.12, "playful", .57, True, True),
    Character.SHY: Traits(.33, .55, .50, 1.28, .94, .46, (3.4, 5.2), .73, "shy", .38, False, False),
}
CAST = tuple(TRAITS)


class Call(StrEnum):
    HELLO = "Saluto"
    REPLY = "Risposta"
    WALK = "Richiamo in marcia"
    REST = "Verso sommesso"
    OBJECT = "Scoperta"
    INVITE = "Invito a giocare"
    PLAY = "Verso di gioco"
    ALARM = "Allerta"


PRIORITY = {
    Call.ALARM: 5, Call.HELLO: 3, Call.REPLY: 3, Call.INVITE: 4,
    Call.PLAY: 2, Call.OBJECT: 2, Call.WALK: 1, Call.REST: 0,
}
VARIANTS = 4


@dataclass(frozen=True)
class Vocalization:
    tick: int
    actor: int
    call: Call
    voice: str
    variant: int
    volume: float
    receiver: int | None = None


class PlayEventKind(StrEnum):
    INVITE = "Invita a giocare"
    CHASE = "Inizia la rincorsa"
    PASS = "Preferisce osservare"


@dataclass(frozen=True)
class PlayEvent:
    tick: int
    owner: int
    peer: int
    kind: PlayEventKind


@dataclass
class Chase:
    owner: int
    peer: int
    accepts_at: float
    ends_at: float
    active: bool = False
