"""Verify Simula's fall, self-righting and walking, with a matched torque-off control."""

import argparse
import csv
from dataclasses import asdict
import json
from math import isclose, hypot
from pathlib import Path

from models.sources import POLICIES
from simulation.getup_trial import (
    FALL_HEIGHT_M, FALL_TILT_DEG, FORCE_N, PULSE_S, PUSH_END, PUSH_TICKS, RISE_LIMIT_TICKS, STAND_CONFIRM_TICKS,
    STAND_HEIGHT_M, STAND_TILT_DEG, TARGET_MPS, WALK_TICKS, GetUpTrial,
)
from simulation.policies import CONTROL_HZ, PolicyBank
from simulation.twin import Twin


def run_trial(twin: Twin, force_n: float, *, cut_on_fall: bool = False) -> GetUpTrial:
    twin.reset()
    if twin.mouth_slot is not None:
        twin.command_mouth(0)
    trial = GetUpTrial(twin, force_n)
    while trial.result is None:
        trial.step()
        assert not twin.data.xfrc_applied.any()
        if cut_on_fall and trial.fall_tick is not None and twin.torque:
            twin.cut_torque()
    assert trial.tick == twin.tick_count and abs(twin.data.time - trial.tick / CONTROL_HZ) < 1e-8
    return trial


def verify_getup(out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    report = {
        "protocol": {"command_mps": TARGET_MPS, "force_n": FORCE_N, "pulse_s": PULSE_S,
                     "max_height_at_fall_m": FALL_HEIGHT_M, "min_tilt_at_fall_deg": FALL_TILT_DEG,
                     "min_height_at_stand_m": STAND_HEIGHT_M, "max_tilt_at_stand_deg": STAND_TILT_DEG,
                     "stand_confirmation_s": STAND_CONFIRM_TICKS / CONTROL_HZ,
                     "rise_timeout_s": RISE_LIMIT_TICKS / CONTROL_HZ, "walk_after_rise_s": WALK_TICKS / CONTROL_HZ},
        "scenes": {},
    }
    bank = PolicyBank()
    with (out / "trajectory.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("scene", "case", "sim_s", "trunk_x_m", "trunk_y_m", "trunk_z_m", "tilt_deg",
                         "body_ground_load_n", "feet_ground_load_n", "force_since_previous_tick_n"))
        for scene in ("becco", "piano"):
            twin = Twin(scene, bank=bank, home_pose="250mm")
            active = run_trial(twin, FORCE_N)
            passive = run_trial(twin, FORCE_N, cut_on_fall=True)
            unpushed = run_trial(twin, 0)
            result = active.result
            fallen = active.fall_tick
            contact = active.samples[fallen] if fallen is not None else None
            match_m = None
            if fallen is not None and fallen == passive.fall_tick:
                match_m = max(hypot(*(p - q for p, q in zip(a.trunk_m, b.trunk_m)))
                              for a, b in zip(active.samples[:fallen + 1], passive.samples[:fallen + 1]))
            checks = {
                "physical_floor_contact_after_pulse": bool(contact and contact.fallen and fallen > PUSH_END),
                "fixed_lateral_impulse": (sum(row.applied_force_n > 0 for row in active.samples) == PUSH_TICKS
                                          and isclose(result.impulse_ns, FORCE_N * PULSE_S)
                                          and active.direction[2] == 0),
                "rises_and_keeps_walking": not result.issues,
                "no_passive_rise_with_matched_fall": (match_m is not None and match_m < 1e-4
                                                     and passive.result.rise_s is None
                                                     and passive.result.issues == ("rialzata non confermata entro 5 s",)),
                "unperturbed_control_stays_up": (unpushed.result.fall_at_s is None and unpushed.result.rise_s is None),
            }
            report["scenes"][scene] = {
                "recovery_policy": active.recovery_policy, "walking_policy": active.twin.gait,
                "trial": asdict(result), "torque_cut_at_fall": asdict(passive.result),
                "no_force": asdict(unpushed.result), "matched_trajectory_until_fall_max_delta_m": match_m,
                "first_fall_sample": asdict(contact) if contact else None,
                "force_axis_world": active.direction.tolist(),
                "last_sample_without_torque": asdict(passive.samples[-1]),
                "checks": {key: bool(value) for key, value in checks.items()},
            }
            for name, trial in (("active", active), ("torque_cut", passive), ("no_force", unpushed)):
                for tick, sample in enumerate(trial.samples):
                    writer.writerow((scene, name, tick / CONTROL_HZ, *sample.trunk_m, sample.tilt_deg,
                                     sample.body_ground_load_n, sample.feet_ground_load_n, sample.applied_force_n))
            print(f"{scene} | minimo {1000 * result.lowest_trunk_m:.1f} mm | rialzata {result.rise_s} s | "
                  f"ripartenza {result.walked_m} m | velocità {result.final_speed_mps} m/s | "
                  f"appoggi alternati {result.alternating_steps_final_s}", flush=True)
    same_weights = PolicyBank.with_walk_candidate(POLICIES / bank.metadata[bank.walk]["file"])
    twin = Twin("becco", bank=same_weights, home_pose="250mm")
    twin.command_mouth(0)
    handoff = GetUpTrial(twin)
    policies = {}
    while handoff.result is None:
        handoff.step()
        policies[handoff.phase] = twin.policy
    report["handoff_with_reference_weights_loaded_as_candidate"] = {
        "first_walk": policies.get("walk"), "rise": policies.get("rise"), "second_walk": policies.get("resume"),
        "passed": (not handoff.result.issues and policies.get("walk") == policies.get("resume") == twin.gait
                   and twin.gait != handoff.recovery_policy and policies.get("rise") == handoff.recovery_policy),
    }
    (out / "result.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                                    encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/reference/getup"))
    args = parser.parse_args()
    report = verify_getup(args.out)
    if not (all(all(result["checks"].values()) for result in report["scenes"].values())
            and report["handoff_with_reference_weights_loaded_as_candidate"]["passed"]):
        raise SystemExit(f"Prova di rialzata fuori soglia. Misure in {args.out}")


if __name__ == "__main__":
    main()
