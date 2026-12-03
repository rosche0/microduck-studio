"""Run an exported VelStand policy and the Pollen reference in the same twin."""

import argparse
import json
from pathlib import Path
from statistics import mean

from models.paths import RUNS
from models.sources import POLICIES, digest, store_checked
from simulation.policies import PolicyBank
from simulation.twin import Twin
from simulation.verify_gait import SPEEDS_MPS, VALIDATION_SEEDS, failures, validation_world, walk


def evaluate(path: Path, baseline_path: Path | None = None, *, robust: bool = False,
             seeds: range = VALIDATION_SEEDS) -> dict:
    bank = PolicyBank.with_walk_candidate(path)
    baseline_bank = PolicyBank.with_walk_candidate(baseline_path) if baseline_path is not None else None
    reference = Twin("becco", home_pose="250mm", bank=baseline_bank)
    candidate = Twin("becco", home_pose="250mm", bank=bank)
    candidate.bank.action(candidate.gait, candidate.observation())
    result = {"model": path.name, "sha256": digest(path.read_bytes()), "scene": "becco", "trials": []}
    key = "pollen" if baseline_path is None else "baseline"
    official = POLICIES / reference.bank.metadata[reference.gait]["file"]
    reference_file = baseline_path or official
    result["baseline"] = {"model": reference_file.name, "sha256": digest(reference_file.read_bytes())}
    for speed in SPEEDS_MPS:
        poses = {"baseline": [], "candidate": []}
        expected = walk(reference, speed, poses=poses["baseline"])
        actual = walk(candidate, speed, poses=poses["candidate"])
        row = {"target_mps": speed, "baseline": expected, "candidate": actual, "issues": failures(actual),
               "poses": poses, "baseline_issues": failures(expected)}
        if key == "pollen":
            row[key] = expected
        result["trials"].append(row)
    if robust:
        result["robustness"] = paired_validation(baseline_bank, bank, key, seeds=seeds)
    return result


def paired_validation(baseline: PolicyBank | None, candidate: PolicyBank, key: str, *,
                      seeds: range = VALIDATION_SEEDS) -> dict:
    trials = []
    for seed in seeds:
        first, settings = validation_world(seed, baseline, "becco")
        last, _ = validation_world(seed, candidate, "becco")
        for speed in SPEEDS_MPS:
            baseline_trial = walk(first, speed)
            pair = {key: baseline_trial, "candidate": walk(last, speed)}
            trials.append({**settings, "target_mps": speed, **pair,
                           "issues": {model: failures(values) for model, values in pair.items()}})
            if key == "pollen":
                trials[-1]["baseline"] = baseline_trial
                trials[-1]["issues"]["baseline"] = trials[-1]["issues"][key]
    summary = []
    for speed in SPEEDS_MPS:
        rows = [row for row in trials if row["target_mps"] == speed]
        measurements = {}
        for model in (key, "candidate"):
            measurements[model] = {
                "passed": sum(not row["issues"][model] for row in rows),
                "mean_abs_error_mps": mean(abs(row[model]["forward_speed_mps"] - speed) for row in rows),
            }
        if key == "pollen":
            measurements["baseline"] = measurements[key]
        summary.append({"target_mps": speed, "cases": len(rows), **measurements})
    return {"seeds": list(seeds), "summary": summary, "trials": trials}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--robust", action="store_true", help="Test both policies on 12 fixed perturbed worlds per speed.")
    parser.add_argument("--seed-start", type=int, default=VALIDATION_SEEDS.start)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--retain-model", action="store_true", help="Save a checked copy beside the Studio result.")
    args = parser.parse_args()
    if args.seed_start < 0:
        parser.error("--seed-start must be nonnegative")
    seeds = range(args.seed_start, args.seed_start + len(VALIDATION_SEEDS))
    try:
        result = evaluate(args.model, args.baseline, robust=args.robust, seeds=seeds)
    except (OSError, RuntimeError, ValueError, FloatingPointError) as exc:
        raise SystemExit(str(exc)) from exc
    signature = result["sha256"][:12]
    if args.baseline is not None:
        signature += "-vs-" + result["baseline"]["sha256"][:12]
    out = args.out or RUNS / "policy-evaluation" / signature / "result.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    if args.retain_model and args.model.resolve() != out.with_name(args.model.name).resolve():
        store_checked(out.with_name(args.model.name), args.model.read_bytes(), result["sha256"])
    out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for row in result["trials"]:
        expected, actual = row["baseline" if args.baseline else "pollen"], row["candidate"]
        issue = ", ".join(row["issues"]) or "entro le soglie"
        reference = "Primo checkpoint" if args.baseline else "Pollen"
        print(f"{row['target_mps']:.2f} m/s | {reference} {expected['forward_speed_mps']:.4f}, rete locale "
              f"{actual['forward_speed_mps']:.4f} m/s | appoggi "
              f"{actual['touchdowns']['left']}/{actual['touchdowns']['right']} | {issue}")
    if args.robust:
        key = "baseline" if args.baseline else "pollen"
        for row in result["robustness"]["summary"]:
            print(f"{row['target_mps']:.2f} m/s | casi entro soglia "
                  f"{row[key]['passed']} -> {row['candidate']['passed']} su {row['cases']}")
    print(f"Report: {out}")


if __name__ == "__main__":
    main()
