"""Run an exported VelStand policy and the Pollen reference in the same twin."""

import argparse
import json
from pathlib import Path

from models.sources import ROOT, digest
from simulation.policies import PolicyBank
from simulation.twin import Twin
from simulation.verify_gait import SPEEDS_MPS, failures, walk


def evaluate(path: Path, baseline_path: Path | None = None) -> dict:
    bank = PolicyBank.with_walk_candidate(path)
    baseline_bank = PolicyBank.with_walk_candidate(baseline_path) if baseline_path is not None else None
    reference = Twin("becco", home_pose="250mm", bank=baseline_bank)
    candidate = Twin("becco", home_pose="250mm", bank=bank)
    candidate.bank.action(candidate.gait, candidate.observation())
    result = {"model": path.name, "sha256": digest(path.read_bytes()), "scene": "becco", "trials": []}
    key = "pollen" if baseline_path is None else "baseline"
    if baseline_path is not None:
        result["baseline"] = {"model": baseline_path.name, "sha256": digest(baseline_path.read_bytes())}
    for speed in SPEEDS_MPS:
        comparisons = {} if baseline_path is None else {key: [], "candidate": []}
        expected = walk(reference, speed, poses=comparisons.get(key))
        actual = walk(candidate, speed, poses=comparisons.get("candidate"))
        row = {"target_mps": speed, key: expected, "candidate": actual, "issues": failures(actual)}
        if comparisons:
            row["poses"] = comparisons
            row["baseline_issues"] = failures(expected)
        result["trials"].append(row)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    try:
        result = evaluate(args.model, args.baseline)
    except (OSError, RuntimeError, ValueError, FloatingPointError) as exc:
        raise SystemExit(str(exc)) from exc
    signature = result["sha256"][:12]
    if args.baseline is not None:
        signature += "-vs-" + result["baseline"]["sha256"][:12]
    out = args.out or ROOT / "runs" / "policy-evaluation" / signature / "result.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for row in result["trials"]:
        expected, actual = row["baseline" if args.baseline else "pollen"], row["candidate"]
        issue = ", ".join(row["issues"]) or "entro le soglie"
        reference = "Primo checkpoint" if args.baseline else "Pollen"
        print(f"{row['target_mps']:.2f} m/s | {reference} {expected['forward_speed_mps']:.4f}, rete locale "
              f"{actual['forward_speed_mps']:.4f} m/s | appoggi "
              f"{actual['touchdowns']['left']}/{actual['touchdowns']['right']} | {issue}")
    print(f"Report: {out}")


if __name__ == "__main__":
    main()
