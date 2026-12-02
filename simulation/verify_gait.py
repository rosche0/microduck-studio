"""Measure closed-loop gait and the unmodified VelStand reference in MuJoCo."""

import argparse
import json
from math import cos, sin
from pathlib import Path
import platform

import mujoco as mj
import numpy as np
import onnxruntime as ort

from simulation.forward_tracking import MAX_POLICY_FORWARD_MPS, MAX_POLICY_LATERAL_MPS, MAX_POLICY_YAW_RAD_S
from simulation.policies import CONTROL_HZ, PolicyBank
from simulation.twin import Twin


SPEEDS_MPS = (0.15, 0.25)
BALANCE_S = 1.5
WALK_S = 5.0
MIN_NORMAL_FORCE_N = 0.04
MIN_SWING_TICKS = 3
VALIDATION_SEEDS = range(12, 24)
LIMITS = {
    "absolute_speed_error_mps": 0.020,
    "touchdowns_per_foot": 4,
    "alternating_touchdowns": 6,
    "minimum_upright": 0.95,
    "maximum_cross_track_m": 0.20,
    "maximum_heading_error_deg": 25.0,
}


def walk(twin: Twin, target_mps: float, balance_s: float = BALANCE_S, *, poses: list | None = None) -> dict:
    twin.reset()
    for _ in range(round(balance_s * CONTROL_HZ)):
        twin.step()
    origin = twin.data.xpos[twin.trunk, :2].copy()
    yaw = twin.state()["yaw_rad"]
    direction = np.array([cos(yaw), sin(yaw)])
    normal = np.array([-sin(yaw), cos(yaw)])
    start = twin.data.time
    floor = twin.model.geom("floor").id
    feet = {twin.model.geom(f"{side}_foot_collision").id: index for index, side in enumerate(("left", "right"))}
    joints = {}
    if poses is not None:
        for i in range(twin.model.njnt):
            joint = twin.model.joint(i)
            if joint.type[0] == mj.mjtJoint.mjJNT_HINGE:
                joints[joint.name] = int(joint.qposadr[0])
    wrench = np.zeros(6)
    airborne = [0, 0]
    touchdowns = []
    positions, headings, upright, applied = [], [], [], []

    twin.command((target_mps, 0.0, 0.0))
    for tick in range(1, round(WALK_S * CONTROL_HZ) + 1):
        twin.step()
        state = twin.state()
        if poses is not None and tick % 2 == 0:
            poses.append({"step": tick, "environments": 1,
                          "root": twin.data.qpos[twin.root_q:twin.root_q + 7].tolist(),
                          "joints": {name: float(twin.data.qpos[address]) for name, address in joints.items()}})
        positions.append(state["xyz_m"][:2])
        headings.append(state["yaw_rad"])
        upright.append(state["upright"])
        applied.append(state["policy_twist"])
        load = [0.0, 0.0]
        for contact_id in range(twin.data.ncon):
            contact = twin.data.contact[contact_id]
            geom1, geom2 = contact.geom
            foot = feet.get(geom2 if geom1 == floor else geom1 if geom2 == floor else -1)
            if foot is not None and contact.efc_address >= 0:
                mj.mj_contactForce(twin.model, twin.data, contact_id, wrench)
                load[foot] += wrench[0]
        for foot, force in enumerate(load):
            if force >= MIN_NORMAL_FORCE_N:
                if airborne[foot] >= MIN_SWING_TICKS:
                    touchdowns.append((tick, "left" if foot == 0 else "right"))
                airborne[foot] = 0
            else:
                airborne[foot] += 1

    elapsed = float(twin.data.time - start)
    travel = np.subtract(positions, origin)
    heading_error = np.rad2deg(np.unwrap([yaw, *headings])[1:] - yaw)
    alternate = sum(prev_tick != tick and prev != foot
                    for (prev_tick, prev), (tick, foot) in zip(touchdowns, touchdowns[1:]))
    return {
        "target_mps": target_mps,
        "elapsed_sim_s": elapsed,
        "distance_forward_m": float(travel[-1] @ direction),
        "forward_speed_mps": float(travel[-1] @ direction / elapsed),
        "world_x_speed_mps": float(travel[-1, 0] / elapsed),
        "heading_change_deg": float(heading_error[-1]),
        "maximum_heading_error_deg": float(np.max(np.abs(heading_error))),
        "cross_track_at_end_m": float(travel[-1] @ normal),
        "maximum_cross_track_m": float(np.max(np.abs(travel @ normal))),
        "minimum_upright": min(upright),
        "peak_abs_torque_nm": twin.peak_torque,
        "peak_abs_policy_twist": np.max(np.abs(applied), axis=0).tolist(),
        "touchdowns": {side: sum(foot == side for _, foot in touchdowns) for side in ("left", "right")},
        "alternating_touchdowns": alternate,
        "touchdown_events": [{"t_s": tick / CONTROL_HZ, "foot": foot} for tick, foot in touchdowns],
    }


def failures(result: dict) -> list[str]:
    problems = []
    if abs(result["forward_speed_mps"] - result["target_mps"]) > LIMITS["absolute_speed_error_mps"]:
        problems.append("forward_speed")
    if (min(result["touchdowns"].values()) < LIMITS["touchdowns_per_foot"]
            or result["alternating_touchdowns"] < LIMITS["alternating_touchdowns"]):
        problems.append("foot_contacts")
    if result["minimum_upright"] < LIMITS["minimum_upright"]:
        problems.append("upright")
    if (result["maximum_cross_track_m"] > LIMITS["maximum_cross_track_m"]
            or result["maximum_heading_error_deg"] > LIMITS["maximum_heading_error_deg"]):
        problems.append("heading")
    bounds = [MAX_POLICY_FORWARD_MPS, MAX_POLICY_LATERAL_MPS, MAX_POLICY_YAW_RAD_S]
    if np.any(np.asarray(result["peak_abs_policy_twist"]) > np.asarray(bounds) + 1e-6):
        problems.append("policy_bounds")
    return problems


def validation_world(seed: int, bank: PolicyBank | None = None, scene: str = "piano") -> tuple[Twin, dict]:
    rng = np.random.default_rng(seed)
    voltage = float(rng.uniform(6.5, 8.2))
    sag = float(rng.uniform(0.0, 0.2))
    friction = float(rng.uniform(0.7, 1.3))
    delay_ticks = int(rng.integers(0, 3))
    twin = Twin(scene, bank=bank, home_pose="250mm", voltage=voltage, sag=sag, delay_ticks=delay_ticks)
    for geom in ("floor", "left_foot_collision", "right_foot_collision"):
        twin.model.geom(geom).friction[0] = friction
    return twin, {"seed": seed, "voltage_v": voltage, "sag_gain": sag,
                  "sliding_friction": friction, "delay_ticks": delay_ticks}


def verify_gait() -> dict:
    bank = PolicyBank()
    reference = Twin(bank=bank, forward_tracking=False)
    home_only = Twin(bank=bank, home_pose="250mm", forward_tracking=False)
    studio = Twin(bank=bank, home_pose="250mm")
    beak = Twin("becco", bank=bank, home_pose="250mm")
    trials = {
        "pollen_home_raw": [walk(reference, speed) for speed in SPEEDS_MPS],
        "studio_home_raw": [walk(home_only, speed) for speed in SPEEDS_MPS],
        "studio_tracked": [walk(studio, speed) for speed in SPEEDS_MPS],
        "studio_from_reset": [walk(studio, speed, balance_s=0.0) for speed in SPEEDS_MPS],
        "studio_beak": [walk(beak, speed) for speed in SPEEDS_MPS],
    }
    validation = []
    for seed in VALIDATION_SEEDS:
        twin, profile = validation_world(seed, bank)
        validation.append({**profile, "runs": [walk(twin, speed) for speed in SPEEDS_MPS]})
    checked = {name: trials[name] for name in ("studio_tracked", "studio_from_reset", "studio_beak")}
    checked.update({f"seed_{entry['seed']}": entry["runs"] for entry in validation})
    errors = {}
    for profile, runs in checked.items():
        for row in runs:
            problems = failures(row)
            if problems:
                errors[f"{profile}/{row['target_mps']}"] = problems
    return {
        "versions": {"python": platform.python_version(), "mujoco": mj.__version__,
                     "onnxruntime": ort.__version__, "numpy": np.__version__},
        "policy": bank.walk,
        "protocol": {"walk_s": WALK_S, "balance_s": BALANCE_S, "control_hz": CONTROL_HZ,
                     "minimum_touchdown_normal_force_n": MIN_NORMAL_FORCE_N,
                     "minimum_swing_before_touchdown_s": MIN_SWING_TICKS / CONTROL_HZ},
        "limits": LIMITS,
        "trials": trials,
        "validation": validation,
        "failures": errors,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/reference/gait-tracking.json"))
    args = parser.parse_args()
    report = verify_gait()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for before, after in zip(report["trials"]["pollen_home_raw"], report["trials"]["studio_tracked"]):
        print(f"{after['target_mps']:.2f} m/s: {before['forward_speed_mps']:.4f} -> "
              f"{after['forward_speed_mps']:.4f} m/s, appoggi {after['touchdowns']}")
    if report["failures"]:
        raise SystemExit(f"Scostamenti nelle prove Studio: {report['failures']}")
    print(f"Marcia verificata. {len(report['validation'])} configurazioni di validazione. Report: {args.out}")


if __name__ == "__main__":
    main()
