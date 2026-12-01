"""Reproduce the Windows sensitivity sweep of the v10 reference gait."""

import argparse
import json
from pathlib import Path

import numpy as np

from models.sources import verify
from simulation.policies import PolicyBank
from simulation.twin import Twin
from simulation.upstream import inference
from simulation.verify import locomotion


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=Path("runs/reference/robustness.json"))
    cli.add_argument("--trials", type=int, default=12)
    args = cli.parse_args()
    if args.trials < 1:
        cli.error("--trials deve essere positivo")
    verify()
    bank = PolicyBank()
    upstream = inference()
    tests = []
    for seed in range(args.trials):
        rng = np.random.default_rng(seed)
        voltage = float(rng.uniform(*upstream.BAM_VIN_RANGE))
        sag = float(rng.uniform(*upstream.BAM_VIN_DROP_GAIN_RANGE))
        friction = float(rng.uniform(0.7, 1.3))
        latency = int(rng.integers(0, 3))
        twin = Twin(bank=bank, voltage=voltage, sag=sag, delay_ticks=latency, forward_tracking=False)
        for geom in ("floor", "left_foot_collision", "right_foot_collision"):
            twin.model.geom(geom).friction[0] = friction
        movement = locomotion(twin, (0.25, 0.0, 0.0), None, str(seed))
        tests.append({
            "seed": seed, "bam_voltage_v": voltage, "sag_gain": sag, "sliding_friction": friction,
            "command_delay_ms": 20 * latency, **movement,
            "advanced_30_cm_while_upright": movement["distance_m"][0] >= 0.30 and movement["minimum_upright"] > 0.9,
            "tracking_within_25_percent": abs(movement["average_forward_mps"] / 0.25 - 1) <= 0.25,
        })
    result = {
        "scene": "scene_backlash.xml",
        "policy_set": "v10",
        "experiments": len(tests),
        "passed_advancement": sum(row["advanced_30_cm_while_upright"] for row in tests),
        "passed_tracking": sum(row["tracking_within_25_percent"] for row in tests),
        "distance_m_median": float(np.median([row["distance_m"][0] for row in tests])),
        "cases": tests,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print({name: value for name, value in result.items() if name != "cases"})


if __name__ == "__main__":
    main()
