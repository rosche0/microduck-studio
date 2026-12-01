"""Reproduce the mesh-to-floor measurements before and after HOME calibration."""

import argparse
import json
from pathlib import Path

import mujoco as mj
import numpy as np

from models.sources import verify
from simulation.policies import PolicyBank
from simulation.twin import Twin


def measure_pose(twin, data=None) -> dict:
    data = twin.data if data is None else data
    floor = twin.model.geom("floor").id
    lower, upper = twin.visual_bounds(data)
    soles = [twin.model.site(name).id for name in ("left_foot", "right_foot")]
    root = data.subtree_com[twin.trunk]
    return {
        "size_xyz_mm": (1000 * (upper - lower)).tolist(),
        "floor_to_top_mm": 1000 * float(upper[2] - data.geom_xpos[floor, 2]),
        "lowest_sole_to_floor_mm": 1000 * float(lower[2] - data.geom_xpos[floor, 2]),
        "trunk_height_mm": 1000 * float(data.xpos[twin.trunk, 2]),
        "sagittal_com_offset_from_foot_sites_mm": 1000 * float(root[0] - data.site_xpos[soles, 0].mean()),
        "upright": float(data.xmat[twin.trunk, 8]),
        "floor_contacts": sum(floor in (contact.geom1, contact.geom2) for contact in data.contact),
        "self_contacts": sum(floor not in (contact.geom1, contact.geom2) for contact in data.contact),
        "joint_deg": dict(zip(twin.motor_names, np.degrees(data.qpos[twin.motor_q]).tolist(), strict=True)),
    }


def compare() -> dict:
    bank = PolicyBank()
    alpha = Twin(bank=bank)
    home = Twin(bank=bank, home_pose="250mm")
    keyframes = {}
    data = mj.MjData(alpha.model)
    for index in range(alpha.model.nkey):
        mj.mj_resetDataKeyframe(alpha.model, data, index)
        mj.mj_forward(alpha.model, data)
        keyframes[alpha.model.key(index).name] = measure_pose(alpha, data)
    original, corrected = measure_pose(alpha), measure_pose(home)
    motions = {}
    for profile, twin in (("pollen", alpha), ("250mm", home)):
        for _ in range(150):
            twin.step()
        motions[profile + "_live_3s"] = measure_pose(twin)
    geometry = alpha.model.mesh_vert
    return {
        "method": "original visual mesh vertices, transformed in world coordinates with a z=0 plane",
        "pollen_home": original,
        "studio_home_250mm": corrected,
        "published_keyframes": keyframes,
        **motions,
        "identical_mesh_vertices": bool(np.array_equal(geometry, home.model.mesh_vert)),
        "mass_kg": float(alpha.model.body_subtreemass[alpha.trunk]),
    }


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=Path("runs/reference/home-position.json"))
    args = cli.parse_args()
    verify()
    result = compare()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    alpha, home = result["pollen_home"], result["studio_home_250mm"]
    print(f"Ingombro verticale HOME da {alpha['size_xyz_mm'][2]:.3f} a {home['size_xyz_mm'][2]:.3f} mm")
    print(f"Altezza HOME da piano da {alpha['floor_to_top_mm']:.3f} a {home['floor_to_top_mm']:.3f} mm")
    print(f"Altezza da piano a 3 s, HOME 250 {result['250mm_live_3s']['floor_to_top_mm']:.3f} mm")
    print(args.out.resolve())


if __name__ == "__main__":
    main()
