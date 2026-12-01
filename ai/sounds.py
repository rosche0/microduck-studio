"""Play only the unmodified emotion clips shipped by Pollen Robotics."""

from enum import StrEnum

from ai.voice import play
from models.sources import SOURCES


class Cue(StrEnum):
    CONFIRM = "Conferma"
    ERROR = "Errore"
    HAPPY = "Felicità"
    CURIOUS = "Curiosità"


EMOTIONS = {
    Cue.CONFIRM: "yes",
    Cue.ERROR: "no",
    Cue.HAPPY: "laugh",
    Cue.CURIOUS: "curious",
}


def clip(cue: Cue) -> bytes:
    return (SOURCES / "microduck" / "robotd" / "emotions" / f"{EMOTIONS[cue]}.wav").read_bytes()


def emit(cue: Cue) -> int:
    return play(clip(cue))
