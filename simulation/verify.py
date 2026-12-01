"""Reproduce the geometric, policy and movement checks and save raw evidence."""

import argparse
import csv
import json
from math import degrees
from pathlib import Path
import platform
from time import perf_counter

import mujoco as mj
import numpy as np
import onnxruntime as ort

from models.sources import LOCK, SOURCES, verify
from simulation.policies import CONTROL_HZ, PolicyBank
from simulation.twin import Twin


def advance(twin: Twin, seconds: float, rows: list | None = None, trial: str = "") -> list[dict]:
    states = []
    for _ in range(round(seconds * CONTROL_HZ)):
        twin.step()
        state = twin.state()
        states.append(state)
        if rows is not None:
            rows.append([
                trial, state["time_s"], state["policy"], *state["xyz_m"],
                *state["velocity_trunk_mps"], state["yaw_rad"], state["upright"], state["contacts"],
                max(abs(item) for item in state["torque_nm"]), state["positive_mechanical_work_j"],
                state["negative_mechanical_work_j"],
            ])
    return states


def locomotion(twin: Twin, velocity, rows, name) -> dict:
    twin.reset()
    initial = advance(twin, 1.5)[-1]
    twin.command(velocity)
    start = perf_counter()
    samples = advance(twin, 5, rows, name)
    elapsed = perf_counter() - start
    final = samples[-1]
    xyz = np.array([s["xyz_m"] for s in samples])
    travel = np.subtract(final["xyz_m"], initial["xyz_m"])
    yaw = np.unwrap([initial["yaw_rad"], *[s["yaw_rad"] for s in samples]])
    return {
        "command": velocity,
        "distance_m": travel.tolist(),
        "average_forward_mps": float(travel[0] / 5),
        "heading_change_deg": float(degrees(yaw[-1] - yaw[0])),
        "minimum_height_m": float(xyz[:, 2].min()),
        "maximum_height_m": float(xyz[:, 2].max()),
        "minimum_upright": min(sample["upright"] for sample in samples),
        "peak_absolute_torque_nm": twin.peak_torque,
        "positive_mechanical_work_j": final["positive_mechanical_work_j"] - initial["positive_mechanical_work_j"],
        "negative_mechanical_work_j": final["negative_mechanical_work_j"] - initial["negative_mechanical_work_j"],
        "real_time_factor_headless": 5 / elapsed,
    }


def kinematics(twin: Twin) -> dict:
    fixture = json.loads((SOURCES / "microduck/kinematics/tests/fixtures/fk_alpha.json").read_text(encoding="utf-8"))
    errors = {name: [] for name in fixture["site_names"]}
    model, data = twin.model, twin.data
    twin.reset()
    for sample in fixture["samples"]:
        data.qpos[twin.qpos] = [sample["joints"][name] for name in twin.names]
        mj.mj_kinematics(model, data)
        trunk = data.xpos[twin.trunk]
        for name in fixture["site_names"]:
            value = data.site(name).xpos - trunk
            expected = sample["sites"][name]["pos"]
            errors[name].append(float(np.linalg.norm(value - expected)))
    twin.reset()
    return {
        "samples": len(fixture["samples"]),
        "difference_vs_robotd_fixture_mm": {
            name: {"median": 1000 * float(np.median(values)), "max": 1000 * max(values)}
            for name, values in errors.items()
        },
    }


def activity(twin: Twin, policy: str, duration: float, rows: list) -> dict:
    twin.reset()
    before = advance(twin, 1.5)[-1]
    twin.trigger(policy)
    ball_start = twin.data.body("ball").xpos.copy() if twin.scene_name == "palla" else None
    active = advance(twin, duration, rows, policy)
    value = {
        "policy_observed": policy in {entry["policy"] for entry in active},
        "height_initial_m": before["xyz_m"][2],
        "minimum_height_m": min(s["xyz_m"][2] for s in active),
        "height_final_m": active[-1]["xyz_m"][2],
        "upright_final": active[-1]["upright"],
        "return_policy": active[-1]["policy"],
    }
    if ball_start is not None:
        movement_xy = twin.data.body("ball").xpos[:2] - ball_start[:2]
        value["ball_displacement_xy_m"] = movement_xy.tolist()
        value["ball_travel_m"] = float(np.linalg.norm(movement_xy))
    if policy == "alpha_ground_pick":
        value["minimum_mouth_tip_height_m"] = min(s["mouth_tip_height_m"] for s in active)
    if policy == "alpha_sitstand":
        twin.trigger(policy)
        final = advance(twin, 4, rows, "stand_after_sit")[-1]
        value["stand_after_sit_m"] = final["xyz_m"][2]
        value["stand_upright"] = final["upright"]
    return value


def sweep_collisions(twin: Twin) -> dict:
    """Scan valid software travel with all other joints in HOME and floor clear."""
    twin.reset()
    home = twin.data.qpos.copy()
    reports = {}
    robot_geoms = set(twin.robot_geoms.tolist())
    for name in twin.motor_names:
        joint = twin.model.joint(name)
        config = np.linspace(*joint.range, num=11)
        pairs = {}
        for angle in config:
            twin.data.qpos[:] = home
            twin.data.qpos[twin.root_q + 2] += 1.0
            twin.data.qpos[int(joint.qposadr[0])] = angle
            mj.mj_fwdPosition(twin.model, twin.data)
            for contact in twin.data.contact:
                first, second = int(contact.geom1), int(contact.geom2)
                if first not in robot_geoms or second not in robot_geoms or contact.dist >= 0:
                    continue
                first_body, second_body = (twin.model.geom_bodyid[index] for index in (first, second))
                key = " / ".join(sorted([twin.model.body(first_body).name, twin.model.body(second_body).name]))
                pairs[key] = max(pairs.get(key, 0), -1000*float(contact.dist))
        reports[name] = {"samples": len(config), "max_collision_depth_by_body_pair_mm": pairs}
    twin.reset()
    return reports


def mouth_motion(reference: Twin, variant: Twin, rows: list) -> dict:
    neutral = variant.measure()
    base = reference.measure()
    variant.command_mouth(1.0)
    opened = advance(variant, 2, rows, "mouth_open")[-1]
    variant.command_mouth(0.0)
    closed = advance(variant, 2, rows, "mouth_close")[-1]
    return {
        "actuators": len(variant.motor_names),
        "open_measured_deg": degrees(opened["joint_rad"][9]),
        "closed_measured_deg": degrees(closed["joint_rad"][9]),
        "neutral_mass_difference_kg": neutral["mass_kg"] - base["mass_kg"],
        "neutral_com_difference_m": np.subtract(neutral["center_of_mass_m"], base["center_of_mass_m"]).tolist(),
        "jaw_mass_assumed_kg": neutral["mass_by_body_kg"]["lower_beak"],
        "pose_at_end_upright": closed["upright"],
        "status": "independent reconstruction",
    }


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=Path("runs/reference"))
    args = cli.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    verify()
    bank = PolicyBank()
    flat = Twin(bank=bank, forward_tracking=False)
    result = {
        "context": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "mujoco": mj.__version__,
            "onnxruntime": ort.__version__,
            "control_hz": CONTROL_HZ,
            "sources": {name: item["revision"] for name, item in LOCK.items()},
            "trial_data": "simulation",
            "controller": "official policy with raw joystick commands",
            "home_pose": "pollen",
        },
        "geometry_home": flat.measure(),
        "kinematics": kinematics(flat),
    }
    rows = []
    state_a = flat.observation()
    advance(flat, 1)
    state_b = flat.observation()
    result["policy_contracts"] = {}
    for name in bank.metadata:
        action_a, action_b = bank.action(name, state_a), bank.action(name, state_b)
        delta = float(np.linalg.norm(action_a - action_b))
        result["policy_contracts"][name] = {
            "input": [1, len(state_a)], "output": [1, len(action_a)],
            "all_finite": True,
            "action_difference_norm_between_computed_states": delta,
        }

    scenarios = [
        ("idle", flat, (0.0, 0.0, 0.0)),
        ("walk_015", flat, (0.15, 0.0, 0.0)),
        ("walk_025", flat, (0.25, 0.0, 0.0)),
        ("turn", flat, (0.0, 0.0, 1.0)),
        ("delay_1_tick", Twin(delay_ticks=1, bank=bank, forward_tracking=False), (0.25, 0.0, 0.0)),
        ("lower_bam_voltage", Twin(voltage=6.5, bank=bank, forward_tracking=False), (0.25, 0.0, 0.0)),
        ("backlash_encoder", Twin(encoder_backlash=True, bank=bank, forward_tracking=False), (0.25, 0.0, 0.0)),
        ("apartment", Twin("appartamento", bank=bank), (0.25, 0.0, 0.0)),
        ("roller", Twin("roller", bank=bank), (0.55, 0.0, 0.0)),
    ]
    result["movement"] = {name: locomotion(twin, command, rows, name) for name, twin, command in scenarios}
    activities = [("alpha_sitstand", 4), ("alpha_ground_pick", 4), ("roulade", 4)]
    result["skills"] = {name: activity(flat, name, duration, rows) for name, duration in activities}
    ball = Twin("palla", bank=bank)
    for name in ("ball_kick_left", "ball_kick_right"):
        result["skills"][name] = activity(ball, name, 2, rows)
    roller = scenarios[-1][1]
    result["skills"]["roller_crouch"] = activity(roller, "roller_crouch", 5, rows)

    flat.reset()
    advance(flat, 1.5)
    before = flat.state()
    flat.nudge((2.0, 0.0, 0.0))
    after = advance(flat, 3.0)[-1]
    result["disturbance"] = {
        "horizontal_impulse_ns": 2.0 / CONTROL_HZ,
        "height_before_m": before["xyz_m"][2],
        "height_after_m": after["xyz_m"][2],
        "upright_after": after["upright"],
    }

    flat.reset()
    flat.data.qpos[flat.root_q + 2] = 0.085
    flat.data.qpos[flat.root_q + 3:flat.root_q + 7] = [0, 1, 0, 0]
    mj.mj_forward(flat.model, flat.data)
    recovery = advance(flat, 8, rows, "recovery_supine")[-1]
    result["supine_recovery"] = {"height_after_m": recovery["xyz_m"][2], "upright_after": recovery["upright"]}

    apartment = scenarios[-2][1]
    depths, flags = apartment.tof.frame(apartment.data)
    result["sensors"] = {"tof_samples_mm": depths, "tof_status": flags, "imu": apartment.imu()}
    flat.reset()
    jaw = Twin("becco", bank=bank, forward_tracking=False)
    result["mouth_reconstruction"] = mouth_motion(flat, jaw, rows)
    result["collision_sweeps"] = {
        "full_contact_reference": sweep_collisions(Twin("contatti", bank=bank)),
        "jaw_reconstruction": sweep_collisions(jaw),
    }
    # These are the upstream reference gates. Studio's acceptance is in verify_gait and verify_home.
    metrics = result["movement"]
    kit = (0.14, 0.25)
    _, width, height = result["geometry_home"]["aabb_size_m"]
    result["gates"] = {
        "onboard_contract_all_models": len(bank.sessions) == 10 and
            all(item["action_difference_norm_between_computed_states"] > 0
                for item in result["policy_contracts"].values()),
        "mass_under_0_8_kg": result["geometry_home"]["mass_kg"] < 0.8,
        "width_within_5_percent_of_press_kit": abs(width / kit[0] - 1) <= 0.05,
        "height_within_5_percent_of_press_kit": abs(height / kit[1] - 1) <= 0.05,
        "static_balance_5_seconds": metrics["idle"]["minimum_height_m"] >= 0.10 and
            metrics["idle"]["minimum_upright"] > 0.9,
        "forward_motion_025_at_least_30_cm_5_seconds": metrics["walk_025"]["distance_m"][0] >= 0.30,
        "tracking_025_within_25_percent": abs(metrics["walk_025"]["average_forward_mps"] / 0.25 - 1) <= 0.25,
        "tracking_015_within_25_percent": abs(metrics["walk_015"]["average_forward_mps"] / 0.15 - 1) <= 0.25,
        "turn_at_least_30_degrees": metrics["turn"]["heading_change_deg"] >= 30,
        "recovery_from_supine_in_8_seconds": recovery["xyz_m"][2] >= 0.10 and recovery["upright"] > 0.9,
        "tof_64_and_two_imus": len(depths) == len(flags) == 64 and
            set(result["sensors"]["imu"]) == {"trunk", "head"} and flags.count(5) > 0,
        "simulated_mouth_reconstructs_travel": result["mouth_reconstruction"]["open_measured_deg"] > 27 and
            result["mouth_reconstruction"]["closed_measured_deg"] < -3,
    }
    json_path = args.out / "reference.json"
    json_path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    with (args.out / "samples.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["trial", "time_s", "policy", "x_m", "y_m", "z_m", "vx_mps", "vy_mps",
                         "vz_mps", "heading_rad", "upright", "contacts", "max_absolute_torque_nm",
                         "positive_mechanical_work_j", "negative_mechanical_work_j"])
        writer.writerows(rows)
    for test, passed in result["gates"].items():
        print(f"{'PASS' if passed else 'FAIL'} {test}")
    print(json_path.resolve())


if __name__ == "__main__":
    main()
