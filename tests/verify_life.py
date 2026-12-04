"""Verify autonomous travel, causal greetings and contact in one MuJoCo world."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import mujoco as mj
import numpy as np

from models.paths import RUNS
from simulation.duck_world import DuckWorld
from simulation.life import Action, Life
from simulation.policies import CONTROL_HZ, PolicyBank


def exercise(life: Life, seed: int, seconds: int) -> dict:
    life.reset(seed)
    count = len(life.ducks)
    last = np.array([duck.position for duck in life.ducks])
    path = np.zeros(count)
    low = np.ones(count)
    head = [[] for _ in life.ducks]
    exercised = [set() for _ in life.ducks]
    durations = []
    started = perf_counter()
    for _ in range(seconds * CONTROL_HZ):
        begin = perf_counter()
        life.step()
        durations.append(perf_counter() - begin)
        positions = np.array([duck.position for duck in life.ducks])
        path += np.linalg.norm(positions - last, axis=1)
        last = positions
        for i, duck in enumerate(life.ducks):
            low[i] = min(low[i], duck.twin.data.xmat[duck.twin.trunk, 8])
            head[i].append(duck.twin.data.joint(duck.twin.qualified("head_yaw")).qpos[0])
            exercised[i].add(duck.action)
    wall_s = perf_counter() - started
    greetings = {(e.sender, e.receiver, e.tick): e for e in life.events if e.action == Action.GREET}
    replies = [e for e in life.events if e.action == Action.REPLY]
    delays = []
    for reply in replies:
        original = greetings[reply.receiver, reply.sender, reply.in_reply_to]
        delays.append((reply.tick - original.tick) / CONTROL_HZ)
        assert reply.beak_open_deg > 9 and reply.distance_m < .63
    assert life.world.model.nu == count * 15
    assert len({id(actor.bam) for actor in life.world.actors}) == count
    assert len({id(actor.data) for actor in life.world.actors}) == 1
    assert all(actor.tick_count == seconds * CONTROL_HZ for actor in life.world.actors)
    assert abs(life.world.data.time - seconds) < 1e-8
    assert min(path) > .20 and min(low) > .94
    assert all(np.ptp(samples) > .10 for samples in head)
    if count == 1:
        assert not life.events and {Action.EXPLORE, Action.REST} <= exercised[0]
        assert path[0] > .60
    else:
        assert greetings and replies and Action.APPROACH in set.union(*exercised)
        assert all(.19 <= delay <= 3.2 for delay in delays)
    return {
        "seed": seed, "simulated_s": seconds,
        "distance_m": path.tolist(), "min_upright": low.tolist(),
        "head_yaw_ranges_deg": [float(np.degrees(np.ptp(samples))) for samples in head],
        "greetings": len(greetings), "replies": len(replies),
        "first_reply_s": min((item.tick / CONTROL_HZ for item in replies), default=None),
        "reply_delay_s": delays, "states": [sorted(states) for states in exercised],
        "step_p95_ms": float(np.percentile(durations, 95) * 1000), "wall_s": wall_s,
    }


def verify_no_signal(life: Life) -> dict:
    life.reset(0)
    seen = set()
    for _ in range(8 * CONTROL_HZ):
        life.step()
        seen.update(event.action for event in life.events)
        # Remove actual observed signals between ticks while keeping the same physics.
        life.events.clear()
    assert seen == {Action.GREET}
    return {"greeted": True, "replies_without_signal": 0}


def verify_contact(bank: PolicyBank) -> dict:
    world = DuckWorld(2, bank)
    for i, actor in enumerate(world.actors):
        root = actor.root_q
        world.data.qpos[root:root + 2] = [-.12 + .24 * i, 0]
        world.data.qpos[root + 3:root + 7] = [1, 0, 0, 0] if i == 0 else [0, 0, 0, 1]
    mj.mj_forward(world.model, world.data)
    controls = ((None, None), (None, None))
    for _ in range(45):
        world.step(controls)
    for actor in world.actors:
        actor.command((.17, 0, 0))
    peak = 0.
    steps = 0
    for _ in range(100):
        world.step(controls)
        force = world.contact_forces().get((0, 1), 0.)
        peak = max(peak, force)
        steps += force > 0
    assert peak > .30 and steps > 2
    return {"peak_contact_n": peak, "steps_with_contact": steps}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=RUNS / "life-physics")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    bank = PolicyBank()
    measurements = {}
    for count, seeds in ((1, (0, 7)), (2, (0, 7, 42)), (3, (0,)), (4, (0, 7, 42))):
        life = Life(count, bank)
        measurements[count] = [exercise(life, seed, 14) for seed in seeds]
        if count == 2:
            negative = verify_no_signal(life)
    result = {"autonomous_trials": measurements, "signal_control": negative, "collision_control": verify_contact(bank)}
    (args.out / "verification.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n",
                                                 encoding="utf-8")
    for count, runs in measurements.items():
        print(f"{count} paperotti · {len(runs)} prove · {sum(row['replies'] for row in runs)} risposte", flush=True)
    print(result["collision_control"], flush=True)


if __name__ == "__main__":
    main()
