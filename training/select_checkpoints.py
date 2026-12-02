"""Rank exported walking checkpoints, then retest the winner on separate conditions."""

import argparse
import json
from pathlib import Path
from statistics import mean

from models.sources import digest
from simulation.policies import PolicyBank
from simulation.verify_gait import VALIDATION_SEEDS
from training.evaluate_onnx import evaluate, paired_validation


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("models", type=Path, nargs="+")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--holdout-seed", type=int, default=72)
    args = parser.parse_args()
    selection_seeds = VALIDATION_SEEDS
    holdout = range(args.holdout_seed, args.holdout_seed + len(selection_seeds))
    if args.holdout_seed < 0 or set(selection_seeds).intersection(holdout):
        parser.error("Choose nonnegative holdout seeds outside the selection range.")

    baseline = PolicyBank.with_walk_candidate(args.baseline)
    rankings = []
    for path in args.models:
        candidate = PolicyBank.with_walk_candidate(path)
        measurements = paired_validation(baseline, candidate, "baseline", seeds=selection_seeds)
        results = [row["candidate"] for row in measurements["summary"]]
        counts = [result["passed"] for result in results]
        error = mean(result["mean_abs_error_mps"] for result in results)
        record = {"model": path.name, "sha256": digest(path.read_bytes()), "passed_per_speed": counts,
                  "mean_abs_error_mps": error, "measurements": measurements}
        rankings.append(((-min(counts), -sum(counts), error), path, record))
        print(f"{path.name} | prove entro soglia {counts} | errore medio {error:.4f} m/s", flush=True)

    rankings.sort(key=lambda row: row[0])
    _, selected, _ = rankings[0]
    report = evaluate(selected, args.baseline, robust=True, seeds=holdout)
    report["selection"] = {"seeds": list(selection_seeds), "tested_models": len(rankings),
                           "selected": selected.name}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "result.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (args.out / "selection.json").write_text(json.dumps({"selected": selected.name, "holdout": list(holdout),
                                                        "ranked": [record for _, _, record in rankings]},
                                                       indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Selezionato {selected.name}. Prove indipendenti in {args.out / 'result.json'}", flush=True)


if __name__ == "__main__":
    main()
