"""Measure the articulated beak and body during the Pollen ground-pick cycle."""

import argparse
import csv
import json
from math import degrees
from pathlib import Path

from models.sources import ROOT
from simulation.policies import CONTROL_HZ
from simulation.twin import Twin


def measure() -> tuple[dict, list[dict]]:
    twin = Twin("becco", home_pose="250mm")
    twin.command_mouth(0)
    for _ in range(round(1.5 * CONTROL_HZ)):
        twin.step()
    jaw = twin.motor_names.index("mouth")
    initial = twin.state()
    time0 = initial["time_s"]
    rows = []
    twin.trigger("alpha_ground_pick")
    for _ in range(4 * CONTROL_HZ):
        twin.step()
        state = twin.state()
        rows.append({"time_s": state["time_s"] - time0, "policy": state["policy"],
                     "mouth_deg": degrees(state["joint_rad"][jaw]), "torque_nm": state["torque_nm"][jaw],
                     "tip_z_mm": state["mouth_tip_height_m"] * 1000, "upright": state["upright"]})
    peak = max(rows, key=lambda row: row["mouth_deg"])
    reach = min(rows, key=lambda row: row["tip_z_mm"])
    front = next(row for row in rows if row["policy"] != "alpha_ground_pick")
    final = rows[-1]
    return {
        "initial_mouth_deg": degrees(initial["joint_rad"][jaw]),
        "maximum_opening": peak,
        "lowest_reach": reach,
        "policy_return": front,
        "final": final,
        "max_abs_mouth_torque_nm": max(abs(row["torque_nm"]) for row in rows),
        "gates": {
            "opens_during_pick": peak["mouth_deg"] >= 24 and peak["policy"] == "alpha_ground_pick",
            "opens_before_lowest_reach": peak["time_s"] < reach["time_s"],
            "closes_before_handoff": front["mouth_deg"] < 0 and final["mouth_deg"] < -3,
            "near_floor_and_recovers": reach["tip_z_mm"] < 26 and final["upright"] > 0.97,
        },
    }, rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "runs" / "reference" / "ground-pick")
    args = parser.parse_args()
    report, rows = measure()
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "result.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    with (args.out / "trajectory.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Becco in gradi: {report['initial_mouth_deg']:.2f} -> {report['maximum_opening']['mouth_deg']:.2f} -> "
          f"{report['final']['mouth_deg']:.2f}, punta a {report['lowest_reach']['tip_z_mm']:.2f} mm dal piano")
    if not all(report["gates"].values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
