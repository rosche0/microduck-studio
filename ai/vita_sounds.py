"""Short, non-speaking calls rendered with the Microduck voice synthesizer."""

from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile

from simulation.life_traits import Call, Vocalization


BANK = Path(__file__).with_name("assets") / "vita" / "bank.zip"
RECIPES = {
    Call.HELLO: "greet", Call.REPLY: "chirp", Call.WALK: "chirp", Call.REST: "coo",
    Call.OBJECT: "inquire", Call.INVITE: "inquire", Call.PLAY: "bwep", Call.ALARM: "alarm",
}


@lru_cache(maxsize=24)
def sample(voice: str, recipe: str, variant: int) -> bytes:
    with ZipFile(BANK) as bank:
        return bank.read(f"{voice}/{recipe}-{variant}.wav")


def clip(event: Vocalization) -> bytes:
    return sample(event.voice, RECIPES[event.call], event.variant)
