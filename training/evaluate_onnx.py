"""Run an exported VelStand policy and the Pollen reference in the same twin."""

import argparse
import json
from pathlib import Path

from models.sources import ROOT, digest
from simulation.policies import PolicyBank
from simulation.twin import Twin
from simulation.verify_gait import SPEEDS_MPS, failures, walk


def evaluate(path: Path) -> dict:
    bank = PolicyBank.with_walk_candidate(path)
    reference = Twin("becco", home_pose="250mm")
    candidate = Twin("becco", home_pose="250mm", bank=bank)
    candidate.bank.action(candidate.gait, candidate.observation())
    result = {"model": path.name, "sha256": digest(path.read_bytes()), "scene": "becco", "trials": []}
    for speed in SPEEDS_MPS:
        expected = walk(reference, speed)
        actual = walk(candidate, speed)
        result["trials"].append({"target_mps": speed, "pollen": expected, "candidate": actual,
                                 "issues": failures(actual)})
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    try:
        result = evaluate(args.model)
    except (OSError, RuntimeError, ValueError, FloatingPointError) as exc:
        raise SystemExit(str(exc)) from exc
    out = args.out or ROOT / "runs" / "policy-evaluation" / result["sha256"][:12] / "result.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for row in result["trials"]:
        expected, actual = row["pollen"], row["candidate"]
        issue = ", ".join(row["issues"]) or "entro le soglie"
        print(f"{row['target_mps']:.2f} m/s | Pollen {expected['forward_speed_mps']:.4f}, rete locale "
              f"{actual['forward_speed_mps']:.4f} m/s | appoggi "
              f"{actual['touchdowns']['left']}/{actual['touchdowns']['right']} | {issue}")
    print(f"Report: {out}")


if __name__ == "__main__":
    main()
