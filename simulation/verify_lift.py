"""Verify that the beak holds a free capsule against gravity in MuJoCo."""

import argparse
import csv
from dataclasses import asdict
import json
from pathlib import Path

import mujoco as mj
import numpy as np

from models.paths import RUNS
from simulation.lift_layout import LIFT_SCENE, OBJECT_GEOM, OBJECT_JOINT, SUPPORT_HEIGHT_M
from simulation.lift_trial import MIN_HOLD_S, MIN_RISE_M, LiftTrial
from simulation.policies import CONTROL_HZ
from simulation.twin import Twin


def run(close_beak: bool) -> LiftTrial:
    twin = Twin(LIFT_SCENE, home_pose="250mm")
    assert twin.model.joint(OBJECT_JOINT).type[0] == mj.mjtJoint.mjJNT_FREE
    assert twin.model.neq == 0 and twin.model.opt.gravity[2] == -9.81
    trial = LiftTrial(twin, close_beak=close_beak)
    while trial.result is None:
        trial.step()
        assert not np.any(twin.data.xfrc_applied) and not np.any(twin.data.qfrc_applied)
    return trial


def write_trace(trial: LiftTrial, path: Path) -> None:
    rows = [asdict(sample) for sample in trial.samples]
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=RUNS / "lift")
    out = cli.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    negative, nominal, repeated = run(False), run(True), run(True)
    assert not negative.result.passed and negative.result.peak_clearance_m < MIN_RISE_M, negative.result
    assert nominal.result.passed and repeated.result == nominal.result, nominal.result
    twin = nominal.twin
    rod_body = twin.model.geom(OBJECT_GEOM).bodyid[0]
    twin.command_mouth(1.0)
    for tick in range(2 * CONTROL_HZ):
        twin.step()
        sample = nominal.measure()
        if sample.clearance_m < 0:
            break
    assert not sample.opposed and sample.clearance_m < 0, sample
    report = {
        "scene": LIFT_SCENE, "mass_g": float(twin.model.body_mass[rod_body] * 1000),
        "support_mm": SUPPORT_HEIGHT_M * 1000, "required_clearance_mm": MIN_RISE_M * 1000,
        "required_hold_s": MIN_HOLD_S, "gravity_mps2": twin.model.opt.gravity.tolist(),
        "object_free_joint": True, "equality_constraints": twin.model.neq, "applied_forces": False,
        "open_beak": asdict(negative.result), "closed_beak": asdict(nominal.result),
        "repeat_matches": True, "falls_after_release_s": (tick + 1) / CONTROL_HZ,
    }
    (out / "result.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    write_trace(negative, out / "open-beak.csv")
    write_trace(nominal, out / "closed-beak.csv")
    print(f"Presa verificata: {nominal.result.final_clearance_m * 1000:.2f} mm, {nominal.result.held_s:.2f} s.")


if __name__ == "__main__":
    main()
