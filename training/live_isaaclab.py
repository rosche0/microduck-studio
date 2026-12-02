"""Send measured poses from the pinned Isaac Lab Newton rollout to Studio."""

import json
from time import monotonic

from training.progress import FRAME_PREFIX


def install() -> None:
    import torch
    from isaaclab.utils.warp import to_torch
    from isaaclab_rl.entrypoints.backends import train_rsl_rl

    wrap = train_rsl_rl.wrap_rsl_rl_env

    def wrap_with_stream(env, agent_cfg):
        wrapped = wrap(env, agent_cfg)
        robot = wrapped.unwrapped.scene["robot"]
        origins = wrapped.unwrapped.scene.env_origins
        origins = origins if isinstance(origins, torch.Tensor) else to_torch(origins)
        names = robot.joint_names
        worlds = wrapped.num_envs
        print(f'"cuda:0" : "{torch.cuda.get_device_name(0)}"', flush=True)
        step = wrapped.step
        counter, next_frame = 0, 0.0
        enabled = True

        def capture(actions):
            nonlocal counter, next_frame, enabled
            result = step(actions)
            counter += 1
            now = monotonic()
            if enabled and now >= next_frame:
                next_frame = now + 0.10
                try:
                    count = min(4, worlds)
                    root = robot.data.root_link_pose_w.torch[:count]
                    angles = robot.data.joint_pos.torch[:count]
                    # Newton transform quaternions are XYZW, MuJoCo reads WXYZ.
                    pose = torch.cat((root[:, :3] - origins[:count], root[:, 6:7], root[:, 3:6], angles), dim=1)
                    state = [{"root": row[:7], "joints": dict(zip(names, row[7:], strict=True))}
                             for row in pose.detach().cpu().tolist()]
                    packet = {"step": counter, "environments": worlds, **state[0], "samples": state}
                    print(FRAME_PREFIX + json.dumps(packet, separators=(",", ":"), allow_nan=False), flush=True)
                except (RuntimeError, ValueError) as exc:
                    enabled = False
                    print(f"[Studio] Flusso pose Newton interrotto. {exc}", flush=True)
            return result

        wrapped.step = capture
        return wrapped

    train_rsl_rl.wrap_rsl_rl_env = wrap_with_stream
