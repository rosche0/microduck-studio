"""Measure Vita's real locomotion, social calls and play decisions."""

import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import wave
from zipfile import ZipFile

import numpy as np

from ai.vita_sounds import BANK, RECIPES
from models.paths import RUNS
from simulation.life import Action, Life
from simulation.life_traits import TRAITS, VARIANTS, Call, Character, PlayEventKind
from simulation.policies import CONTROL_HZ, PolicyBank


def verify_bank() -> dict:
    expected = {f"{traits.voice}/{kind}-{variant}.wav" for traits in TRAITS.values()
                for kind in set(RECIPES.values()) for variant in range(VARIANTS)}
    digests, durations, peaks = set(), [], []
    with ZipFile(BANK) as bank:
        assert set(bank.namelist()) == expected and bank.testzip() is None
        for name in bank.namelist():
            contents = bank.read(name)
            digests.add(sha256(contents).hexdigest())
            with wave.open(BytesIO(contents)) as stream:
                assert (stream.getframerate(), stream.getnchannels(), stream.getsampwidth()) == (48000, 1, 2)
                durations.append(stream.getnframes() / stream.getframerate())
                samples = np.frombuffer(stream.readframes(stream.getnframes()), dtype="<i2").astype(float) / 32768
                assert np.sqrt(np.mean(samples**2)) > .025, name
                peaks.append(float(np.max(np.abs(samples))))
    assert len(digests) == len(expected) and min(durations) > .07 and max(peaks) < .98
    return {"clips": len(digests), "families": sorted(set(RECIPES.values())),
            "min_duration_s": min(durations), "max_duration_s": max(durations), "peak": max(peaks)}


def exercise(life: Life, seed: int, seconds: int) -> dict:
    life.reset(seed)
    last_positions = np.array([duck.position for duck in life.ducks])
    game_distance: Counter[Action] = Counter()
    pace = []
    for _ in range(seconds * CONTROL_HZ):
        speeds = [float(np.linalg.norm(d.twin.data.qvel[d.twin.root_v:d.twin.root_v + 2])) for d in life.ducks]
        life.step()
        positions = np.array([duck.position for duck in life.ducks])
        delta = np.linalg.norm(positions - last_positions, axis=1)
        last_positions = positions
        for duck, distance in zip(life.ducks, delta, strict=True):
            if duck.action in (Action.RUN, Action.CHASE):
                game_distance[duck.action] += float(distance)
        for sound in life.frame_calls:
            if sound.call in (Call.WALK, Call.PLAY):
                pace.append(speeds[sound.actor])
    assert pace and min(pace) > .047
    variants = {}
    for event in life.vocalizations:
        key = event.actor, event.call
        assert variants.get(key) != event.variant
        variants[key] = event.variant
    calls = {(cue.actor, cue.receiver, cue.tick, cue.call) for cue in life.vocalizations}
    for event in life.events:
        kind = Call.HELLO if event.action is Action.GREET else Call.REPLY
        assert (event.sender, event.receiver, event.tick, kind) in calls
    invitations = {(event.owner, event.peer): event.tick for event in life.play_events
                   if event.kind is PlayEventKind.INVITE}
    for event in life.play_events:
        if event.kind is PlayEventKind.CHASE:
            assert any(invite.owner == event.owner and invite.peer == event.peer and invite.tick < event.tick
                       for invite in life.play_events if invite.kind is PlayEventKind.INVITE)
        if event.kind is PlayEventKind.PASS:
            assert (event.peer, event.owner) in invitations
    assert all(event.beak_open_deg > 9 for event in life.events)
    return {"seed": seed, "simulated_s": seconds,
            "counts": dict(Counter(sound.call.value for sound in life.vocalizations)),
            "game": [{"type": event.kind.value, "time_s": event.tick / CONTROL_HZ, "actor": event.owner,
                      "peer": event.peer} for event in life.play_events],
            "game_distance_m": dict(game_distance), "slowest_walking_call_m_s": min(pace),
            "answer_delay_s": {duck.character.value: [(event.tick - event.in_reply_to) / CONTROL_HZ
                                                      for event in life.events if event.sender == duck.number
                                                      and event.in_reply_to is not None] for duck in life.ducks}}


def main() -> None:
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("--out", type=Path, default=RUNS / "vita-traits")
    output = command.parse_args().out
    output.mkdir(parents=True, exist_ok=True)
    voices = verify_bank()
    bank = PolicyBank()
    animals = Life(3, bank)
    trials = [exercise(animals, seed, 16) for seed in (0, 7, 42)]
    for trial in trials:
        assert all(trial["counts"].get(kind.value, 0) for kind in
                   (Call.HELLO, Call.REPLY, Call.WALK, Call.INVITE, Call.PLAY))
        assert min(trial["game_distance_m"][role] for role in (Action.RUN, Action.CHASE)) > .35
        assert trial["answer_delay_s"][Character.SHY] and min(trial["answer_delay_s"][Character.SHY]) >= .5
    shy = exercise(Life(2, bank, characters=(Character.PLAYFUL, Character.SHY)), 0, 13)
    assert {row["type"] for row in shy["game"]} == {PlayEventKind.INVITE, PlayEventKind.PASS}
    assert not shy["game_distance_m"] and shy["counts"][Call.REPLY]
    alone = exercise(Life(1, bank), 0, 16)
    assert not alone["game"] and alone["counts"][Call.WALK] and alone["counts"][Call.REST]
    report = {"audio_bank": voices, "mixed_flock": trials, "shy_duck": shy, "one_duck": alone}
    (output / "verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                               encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
