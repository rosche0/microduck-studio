"""Verify course dynamics, seeded disturbances and a no-push control."""

import argparse
import csv
from dataclasses import asdict
import json
from math import isclose
from pathlib import Path
from random import Random

from models.paths import RUNS
from simulation.course_layout import COURSE_SCENE, OBSTACLES
from simulation.course_trial import CourseTrial
from simulation.getup_trial import STAND_CONFIRM_TICKS
from simulation.policies import CONTROL_HZ, PolicyBank
from simulation.twin import Twin


DEMO_SEED = 5
VALIDATION_SEEDS = tuple(Random(20261203).sample(range(1000, 2**31), 32))


def run(seed: int, bank: PolicyBank, *, pushes_enabled: bool = True) -> CourseTrial:
    twin = Twin(COURSE_SCENE, home_pose="250mm", bank=bank)
    trial = CourseTrial(twin, seed, pushes_enabled=pushes_enabled)
    assert isclose(twin.measure()["aabb_size_m"][2], 0.250, abs_tol=0.00001)
    while trial.result is None:
        trial.step()
    assert isclose(twin.data.time, trial.result.duration_s, abs_tol=1e-7)
    assert not twin.data.xfrc_applied.any()
    command_impulse = sum(abs(p.lateral_force_n) * p.duration_s for p in trial.result.pushes)
    applied_impulse = sum(sample.applied_force_n for sample in trial.samples) / CONTROL_HZ
    assert isclose(command_impulse, applied_impulse, abs_tol=1e-10)
    for recovery in trial.result.recoveries:
        assert trial.samples[round(recovery.fall_at_s * CONTROL_HZ)].fallen
        upright = round(recovery.standing_at_s * CONTROL_HZ)
        assert all(sample.stable for sample in trial.samples[upright - STAND_CONFIRM_TICKS + 1:upright + 1])
    return trial


def write_trace(trial: CourseTrial, path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(("time_s", "x_m", "y_m", "z_m", "tilt_deg", "body_ground_load_n", "feet_ground_load_n", "push_n"))
        for tick, sample in enumerate(trial.samples):
            writer.writerow((tick / CONTROL_HZ, *sample.trunk_m, sample.tilt_deg,
                             sample.body_ground_load_n, sample.feet_ground_load_n, sample.applied_force_n))


def completed(trial: CourseTrial) -> bool:
    result = trial.result
    return result.arrived and not result.issues and len(result.crossed) == len(OBSTACLES)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=RUNS / "reference" / "obstacle-course")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    bank = PolicyBank()
    demo = run(DEMO_SEED, bank)
    repeat = run(DEMO_SEED, bank)
    control = run(DEMO_SEED, bank, pushes_enabled=False)
    validation = []
    for seed in VALIDATION_SEEDS:
        trial = run(seed, bank)
        validation.append(asdict(trial.result))
    count = sum(row["arrived"] and not row["issues"] and row["falls"] > 0
                and len(row["recoveries"]) == row["falls"] for row in validation)
    report = {
        "demo": asdict(demo.result), "control": asdict(control.result),
        "deterministic_replay": demo.samples == repeat.samples and demo.result == repeat.result,
        "validation_full_successes": count, "validation": validation,
    }
    (args.out / "result.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    write_trace(demo, args.out / "demo-trajectory.csv")
    print(f"Percorso con caduta, rialzata e traguardo: {count}/{len(validation)} semi indipendenti. {args.out}")
    assert report["deterministic_replay"]
    assert completed(control) and not control.result.falls and not control.result.pushes
    assert completed(demo) and len(demo.result.contacted) == len(OBSTACLES)
    assert len(demo.result.pushes) == 3 and demo.result.falls == len(demo.result.recoveries) > 0
    assert count == len(validation), [row["seed"] for row in validation if row["issues"] or not row["falls"]]


if __name__ == "__main__":
    main()
