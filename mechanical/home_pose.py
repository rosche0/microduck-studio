"""Fit the declared 250 mm height by changing the stance of the Alpha model."""

import mujoco as mj
import numpy as np
from scipy.optimize import least_squares


HEIGHT_M = 0.250
SAGITTAL_CHAIN = ("hip_pitch", "knee", "ankle")


def home_250(twin, alpha_qpos: np.ndarray) -> np.ndarray:
    """Keep the original feet orientation and sagittal COM offset in HOME."""
    model = twin.model
    floor = model.geom("floor")
    if floor.type[0] != mj.mjtGeom.mjGEOM_PLANE:
        raise ValueError("La posa HOME 250 richiede il piano di riferimento")
    data = mj.MjData(model)
    data.qpos[:] = alpha_qpos
    mj.mj_fwdPosition(model, data)
    left = [model.joint(f"left_{joint}").id for joint in SAGITTAL_CHAIN]
    right = [model.joint(f"right_{joint}").id for joint in SAGITTAL_CHAIN]
    left_pos = model.jnt_qposadr[left]
    right_pos = model.jnt_qposadr[right]
    joints = [*left, *right]
    positions = model.jnt_qposadr[joints]
    feet = [model.site("left_foot").id, model.site("right_foot").id]
    original_feet = data.site_xmat[feet].copy()
    x_com = data.subtree_com[twin.trunk, 0] - data.site_xpos[feet, 0].mean()
    signs = data.xaxis[left] @ data.xaxis[left[-1]]
    np.testing.assert_allclose(np.abs(signs), 1.0, atol=1e-8, rtol=0.0)
    np.testing.assert_allclose(alpha_qpos[left_pos], -alpha_qpos[right_pos], atol=1e-8, rtol=0.0)

    def residuals(flexion: np.ndarray) -> np.ndarray:
        # Compensate hip/knee rotation at the ankle. All three axes are parallel.
        joint_delta = np.r_[flexion, -(signs[:2] @ flexion)]
        data.qpos[:] = alpha_qpos
        data.qpos[left_pos] += joint_delta
        data.qpos[right_pos] -= joint_delta
        mj.mj_fwdPosition(model, data)
        lower, upper = twin.visual_bounds(data)
        offset = data.subtree_com[twin.trunk, 0] - data.site_xpos[feet, 0].mean()
        return np.array([upper[2] - lower[2] - HEIGHT_M, offset - x_com])

    # Select the crouched branch, with the knees in the same flexion direction as SIT.
    hip_knee_limits = model.jnt_range[left[:2]] - alpha_qpos[left_pos[:2], None]
    result = least_squares(
        residuals, (0.35, 0.70), bounds=(hip_knee_limits[:, 0], hip_knee_limits[:, 1]), gtol=1e-13,
    )
    residual = residuals(result.x)
    limits = model.jnt_range[joints]
    if (not result.success or np.max(np.abs(residual)) > 1e-7 or
            np.any(data.qpos[positions] < limits[:, 0]) or np.any(data.qpos[positions] > limits[:, 1])):
        raise ValueError("Nessuna posa HOME 250 compatibile con i limiti dell'Alpha")
    np.testing.assert_allclose(data.site_xmat[feet], original_feet, atol=1e-8, rtol=0.0)
    # Vertical translation places the lowest sole on the reference plane.
    data.qpos[twin.root_q + 2] += data.geom_xpos[floor.id, 2] - twin.visual_bounds(data)[0][2]
    return data.qpos.copy()
