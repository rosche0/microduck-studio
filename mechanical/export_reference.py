"""Extract exact bindings and mesh placements from the pinned Alpha MJCF."""

import argparse
import json
from pathlib import Path

import mujoco as mj
import numpy as np

from models.sources import LOCK, ROOT, SCENES, verify
from simulation.jaw import STL_FACET
from simulation.twin import Twin


def rotation(quat: np.ndarray) -> np.ndarray:
    values = np.zeros(9)
    mj.mju_quat2Mat(values, quat)
    return values.reshape(3, 3)


def quaternion(matrix: np.ndarray) -> np.ndarray:
    values = np.zeros(4)
    mj.mju_mat2Quat(values, np.ascontiguousarray(matrix).reshape(9))
    return values


def record(twin: Twin) -> dict:
    model, data = twin.model, twin.data
    result = {
        "revision": LOCK["microduck_rl"]["revision"],
        "author": "Pollen Robotics",
        "mesh_license": "CC-BY-NC-SA-4.0",
        "source": LOCK["microduck_rl"]["repository"],
        "scene": twin.scene_name,
        "home_pose": twin.home_pose,
        "world_axis": "X forward, Y left, Z up",
        "length_unit": "mm",
        "frames": [],
        "parts": [],
    }
    for body_index in twin.robot_bodies:
        body = model.body(body_index)
        parent = int(model.body_parentid[body_index])
        specification = {
            "id": int(body_index), "name": body.name, "parent": parent,
            "translation": (1000 * (data.xpos[body_index] if body_index == twin.trunk else body.pos)).tolist(),
            "orientation_wxyz": (data.xquat[body_index] if body_index == twin.trunk else body.quat).tolist(),
            "joint": None,
        }
        # Passive backlash is at zero in HOME. The CAD expressions expose the real motor angles.
        joint_index = int(model.body_jntadr[body_index])
        if joint_index >= 0 and body_index != twin.trunk:
            joint = model.joint(joint_index)
            specification["joint"] = {
                "name": joint.name, "axis": joint.axis.tolist(), "origin": (1000*joint.pos).tolist(),
                "home_deg": float(np.degrees(data.qpos[int(joint.qposadr[0])])),
                "limits_deg": np.degrees(joint.range).tolist(),
            }
        result["frames"].append(specification)

    low, high = [], []
    for geom in twin.visual_geoms:
        mesh_id = model.geom_dataid[geom]
        mesh_name = model.mesh(mesh_id).name
        path = SCENES / "assets" / f"{mesh_name}.stl"
        mesh_rotation = rotation(model.mesh_quat[mesh_id])
        raw_rotation = rotation(model.geom_quat[geom]) @ mesh_rotation.T
        location = model.geom_pos[geom] - raw_rotation @ model.mesh_pos[mesh_id]
        body_id = model.geom_bodyid[geom]
        mesh_points = np.frombuffer(path.read_bytes(), dtype=STL_FACET, offset=84)["vertices"].reshape(-1, 3)
        samples = (mesh_points @ raw_rotation.T + location) @ data.xmat[body_id].reshape(3, 3).T + data.xpos[body_id]
        low.append(samples.min(axis=0))
        high.append(samples.max(axis=0))
        rgba = model.mat_rgba[model.geom_matid[geom]] if model.geom_matid[geom] >= 0 else model.geom_rgba[geom]
        result["parts"].append({
            "name": mesh_name, "geom": int(geom), "body": int(body_id),
            "stl": path.relative_to(ROOT).as_posix(), "facets": int(len(mesh_points) // 3),
            "translation": (1000 * location).tolist(), "orientation_wxyz": quaternion(raw_rotation).tolist(),
            "source_color": rgba.tolist(),
        })
    bounds = [np.min(low, axis=0), np.max(high, axis=0)]
    np.testing.assert_allclose(bounds, twin.visual_bounds(), atol=2e-7, rtol=0)
    result["bounds_mm"] = (1000 * np.array(bounds)).tolist()
    return result


def main() -> None:
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("destination", type=Path)
    args.add_argument("--jaw", action="store_true")
    args.add_argument("--home-250", action="store_true")
    config = args.parse_args()
    verify()
    snapshot = record(Twin("becco" if config.jaw else "piano", home_pose="250mm" if config.home_250 else "pollen"))
    config.destination.parent.mkdir(parents=True, exist_ok=True)
    config.destination.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    print(f"{len(snapshot['parts'])} istanze di mesh · {len(snapshot['frames'])} frame · {config.destination}")


if __name__ == "__main__":
    main()
