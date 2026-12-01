"""Compare directional commands before and after the Studio VelStand feedback."""

import argparse
import csv
import json
from math import cos, sin
from pathlib import Path

import numpy as np

from models.sources import ROOT
from simulation.maneuver_tracking import MAX_POLICY_TWIST
from simulation.policies import CONTROL_HZ, PolicyBank
from simulation.twin import Twin
from simulation.verify_gait import BALANCE_S, WALK_S


COMMANDS = {
    "reverse_015": (-0.15, 0.0, 0.0),
    "reverse_020": (-0.20, 0.0, 0.0),
    "side_left": (0.0, 0.08, 0.0),
    "side_right": (0.0, -0.08, 0.0),
    "turn_left": (0.0, 0.0, 0.60),
    "turn_right": (0.0, 0.0, -0.60),
    "turn_left_100": (0.0, 0.0, 1.0),
    "turn_right_100": (0.0, 0.0, -1.0),
    "curve_left": (0.15, 0.0, 0.35),
    "curve_right": (0.15, 0.0, -0.35),
}
LIMITS = {"vx_mps": 0.030, "vy_mps": 0.027, "yaw_rad_s": 0.13,
          "max_path_error_m": 0.17, "min_upright": 0.95}
VALIDATION_SEEDS = range(42, 54)


def measure(twin: Twin, command: tuple[float, float, float], writer, prefix: str) -> dict:
    twin.reset()
    for _ in range(round(BALANCE_S * CONTROL_HZ)):
        twin.step()
    start = twin.state()
    origin = np.asarray(start["xyz_m"][:2])
    yaw0 = start["yaw_rad"]
    frame = np.array([[cos(yaw0), sin(yaw0)], [-sin(yaw0), cos(yaw0)]])
    angles, samples, path_errors, upright, inputs = [yaw0], [], [], [], []
    vx, vy, wz = command
    twin.command(command)
    for tick in range(1, round(WALK_S * CONTROL_HZ) + 1):
        twin.step()
        row = twin.state()
        time = tick / CONTROL_HZ
        heading = wz * time
        if wz:
            expected = np.array([vx * sin(heading) + vy * (cos(heading) - 1),
                                 vx * (1 - cos(heading)) + vy * sin(heading)]) / wz
        else:
            expected = np.array([vx, vy]) * time
        position = frame @ (np.asarray(row["xyz_m"][:2]) - origin)
        sample = row["velocity_trunk_mps"][:2]
        error = float(np.linalg.norm(expected - position))
        angles.append(row["yaw_rad"])
        samples.append(sample)
        path_errors.append(error)
        upright.append(row["upright"])
        inputs.append(row["policy_twist"])
        if writer is not None:
            writer.writerow((prefix, time, *position, *expected, *sample, angles[-1], upright[-1], *inputs[-1]))
    yaw = float(np.unwrap(angles)[-1] - yaw0)
    return {"requested": command, "mean_twist": [*np.mean(samples, axis=0).tolist(), yaw / WALK_S],
            "yaw_deg": float(np.rad2deg(yaw)), "travel_m": position.tolist(),
            "max_path_error_m": max(path_errors), "min_upright": min(upright),
            "max_abs_policy_twist": np.max(np.abs(inputs), axis=0).tolist()}


def failures(result: dict) -> list[str]:
    errors = abs(np.subtract(result["requested"], result["mean_twist"]))
    failed = [axis for axis, error in zip(("vx_mps", "vy_mps", "yaw_rad_s"), errors) if error > LIMITS[axis]]
    if result["max_path_error_m"] > LIMITS["max_path_error_m"]:
        failed.append("path")
    if result["min_upright"] < LIMITS["min_upright"]:
        failed.append("upright")
    if np.any(np.asarray(result["max_abs_policy_twist"]) > MAX_POLICY_TWIST + 1e-6):
        failed.append("policy_bounds")
    return failed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "runs" / "reference" / "maneuvers")
    parser.add_argument("--exploratory", action="store_true", help="Save results irrespective of the gates.")
    parser.add_argument("--nominal-only", action="store_true", help="Skip the validation variations.")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    bank = PolicyBank()
    report = {"policy": bank.walk, "settle_s": BALANCE_S, "measure_s": WALK_S,
              "limits": LIMITS, "profiles": {}, "validation": {}, "failures": {}}
    validation_seeds = () if args.nominal_only else VALIDATION_SEEDS
    with (args.out / "trajectory.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(("trial", "time_s", "x_m", "y_m", "target_x_m", "target_y_m", "vx_mps", "vy_mps",
                         "yaw_rad", "upright", "policy_vx", "policy_vy", "policy_yaw_rate"))
        for scene in ("piano", "becco"):
            for mode in ("direct", "studio"):
                twin = Twin(scene, bank=bank, home_pose="250mm", forward_tracking=mode == "studio")
                profile = f"{scene}/{mode}"
                trials = report["profiles"][profile] = {}
                for name, twist in COMMANDS.items():
                    trial = f"{profile}/{name}"
                    trials[name] = measure(twin, twist, writer, trial)
                    issues = failures(trials[name])
                    if mode == "studio" and issues:
                        report["failures"][trial] = issues
            for seed in validation_seeds:
                rng = np.random.default_rng(seed)
                voltage = float(rng.uniform(6.7, 8.0))
                sag = float(rng.uniform(0.03, 0.17))
                friction = float(rng.uniform(0.80, 1.20))
                delay = int(rng.integers(0, 3))
                twin = Twin(scene, bank=bank, home_pose="250mm", voltage=voltage, sag=sag, delay_ticks=delay)
                for geom in ("floor", "left_foot_collision", "right_foot_collision"):
                    twin.model.geom(geom).friction[0] = friction
                profile = f"{scene}/seed_{seed}"
                trials = {}
                report["validation"][profile] = {"voltage_v": voltage, "sag": sag, "friction": friction,
                                                 "delay_ticks": delay, "trials": trials}
                for name, twist in COMMANDS.items():
                    trial = f"{profile}/{name}"
                    trials[name] = measure(twin, twist, writer, trial)
                    issues = failures(trials[name])
                    if issues:
                        report["failures"][trial] = issues
    (args.out / "result.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    count = 2 * len(COMMANDS) * (1 + len(validation_seeds))
    print(f"Manovre Studio entro le soglie: {count - len(report['failures'])}/{count}")
    if report["failures"] and not args.exploratory:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
