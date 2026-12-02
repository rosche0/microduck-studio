"""Verify the Simula lateral-push protocol against matched controls."""

import argparse
import csv
from dataclasses import asdict
import json
from math import isclose
from pathlib import Path

import numpy as np

from simulation.policies import CONTROL_HZ, PolicyBank
from simulation.push_trial import (
    BALANCE_TICKS, CONFIRM_TICKS, FORCE_N, LOSS_OF_BALANCE_DEG, PULSE_S, PUSH_AT, PUSH_END, PUSH_TICKS,
    SPEED_ERROR_MPS, STABLE_TILT_DEG, TARGET_MPS, WALK_IN_TICKS, PushTrial,
)
from simulation.twin import Twin


def run_trial(twin: Twin, force_n: float) -> PushTrial:
    twin.reset()
    if twin.mouth_slot is not None:
        twin.command_mouth(0)
    trial = PushTrial(twin, force_n)
    while trial.result is None:
        trial.step()
        assert not twin.data.xfrc_applied.any(), "Force remaining after a controller tick"
    assert trial.tick == twin.tick_count and abs(twin.data.time - trial.tick / CONTROL_HZ) < 1e-8
    return trial


def verify_push(out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    report = {
        "protocol": {"command_mps": TARGET_MPS, "settle_s": BALANCE_TICKS / CONTROL_HZ,
                     "walk_before_push_s": WALK_IN_TICKS / CONTROL_HZ, "force_n": FORCE_N, "pulse_s": PULSE_S,
                     "max_stable_tilt_deg": STABLE_TILT_DEG, "loss_of_balance_tilt_deg": LOSS_OF_BALANCE_DEG,
                     "confirmation_s": CONFIRM_TICKS / CONTROL_HZ, "speed_tolerance_mps": SPEED_ERROR_MPS},
        "scenes": {},
    }
    bank = PolicyBank()
    with (out / "trajectory.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("scene", "case", "sim_s", "trunk_x_m", "trunk_y_m", "tilt_deg", "force_since_previous_tick_n"))
        for scene in ("becco", "piano"):
            twin = Twin(scene, bank=bank, home_pose="250mm")
            control, push, overload = (run_trial(twin, force_n) for force_n in (0.0, FORCE_N, 3.0))
            offset = np.subtract(push.samples[PUSH_END + 15].xy_m, control.samples[PUSH_END + 15].xy_m)
            extra_lateral_m = float(offset @ push.direction[:2])
            before_pairs = list(zip(control.samples[:PUSH_AT + 1], push.samples[:PUSH_AT + 1]))
            position_delta = max(float(np.max(np.abs(np.subtract(a.xy_m, b.xy_m)))) for a, b in before_pairs)
            tilt_delta = max(abs(a.tilt_deg - b.tilt_deg) for a, b in before_pairs)
            checks = {
                "matched_lead_in": position_delta < 1e-8 and tilt_delta < 1e-5,
                "exact_lateral_pulse": (push.direction[2] == 0.0 and abs(push.direction[:2] @ push.forward) < 1e-12
                                        and sum(row.applied_force_n > 0 for row in push.samples) == PUSH_TICKS
                                        and isclose(push.result.impulse_ns, FORCE_N * PULSE_S)),
                "physical_response": extra_lateral_m > 0.02 and push.result.peak_tilt_deg > control.result.peak_tilt_deg + 3,
                "recovers_and_walks": not push.result.issues,
                "overload_reports_failure": ("perdita di equilibrio" in overload.result.issues),
            }
            report["scenes"][scene] = {
                "force_axis_world": push.direction.tolist(), "extra_lateral_vs_control_at_0_30_s_m": extra_lateral_m,
                "matched_lead_in_delta_m": position_delta, "matched_lead_in_delta_deg": tilt_delta,
                "baseline": asdict(control.result), "push": asdict(push.result), "overload_3n": asdict(overload.result),
                "checks": {key: bool(value) for key, value in checks.items()},
            }
            for name, trial in (("baseline", control), ("push", push), ("overload_3n", overload)):
                for tick, sample in enumerate(trial.samples):
                    writer.writerow((scene, name, tick / CONTROL_HZ, *sample.xy_m, sample.tilt_deg, sample.applied_force_n))
            print(f"{scene} | picco {control.result.peak_tilt_deg:.2f} → {push.result.peak_tilt_deg:.2f}° | "
                  f"recupero dopo spinta {push.result.recovery_after_pulse_s} s | "
                  f"{push.result.before_mps:.4f} → {push.result.after_mps:.4f} m/s | "
                  f"appoggi alternati {push.result.alternating_steps_after}", flush=True)
    (out / "result.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                                    encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/reference/lateral-push"))
    args = parser.parse_args()
    report = verify_push(args.out)
    if not all(all(result["checks"].values()) for result in report["scenes"].values()):
        raise SystemExit(f"Prova di spinta fuori soglia. Misure in {args.out}")


if __name__ == "__main__":
    main()
