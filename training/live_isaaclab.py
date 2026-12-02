"""Send measured poses from the pinned Isaac Lab Newton rollout to Studio."""

import json
import os
from pathlib import Path
from shutil import copyfile
from time import monotonic

from training.progress import FRAME_PREFIX


def install() -> None:
    import torch
    import warp as wp
    from isaaclab_rl.entrypoints.backends import train_rsl_rl

    wrap = train_rsl_rl.wrap_rsl_rl_env
    create_runner = train_rsl_rl.create_rsl_rl_runner

    def log_session(env, agent_cfg, log_dir=None, **options):
        runner = create_runner(env, agent_cfg, log_dir=log_dir, **options)
        if log_dir is not None:
            path = Path(log_dir).relative_to(Path.cwd())
            reference = os.getenv("MICRODUCK_NEWTON_REFERENCE")
            if reference:
                copyfile(reference, path / "reference.pt")
            print(f"[INFO] Logging experiment in directory: {path}", flush=True)
        return runner

    def wrap_with_stream(env, agent_cfg):
        wrapped = wrap(env, agent_cfg)
        robot = wrapped.unwrapped.scene["robot"]
        origins = wrapped.unwrapped.scene.env_origins
        origins = origins if isinstance(origins, torch.Tensor) else wp.to_torch(origins)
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
    train_rsl_rl.create_rsl_rl_runner = log_session


def export_only() -> None:
    from isaaclab_rl.entrypoints.backends import play_rsl_rl

    play = play_rsl_rl.play_policy

    def play_one_step(env, policy, args, cfg):
        return play(env, policy, args, cfg, max_steps=1)

    play_rsl_rl.play_policy = play_one_step
