"""Send measured poses from the pinned Isaac Lab Newton rollout to Studio."""

import os
from pathlib import Path
from shutil import copyfile

from training.checkpoint_stop import attach_checkpoint_stop


def install() -> None:
    import torch
    import warp as wp
    from isaaclab_rl.entrypoints.backends import train_rsl_rl
    from training.live_events import LiveRollout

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
        return attach_checkpoint_stop(runner)

    def wrap_with_stream(env, agent_cfg):
        wrapped = wrap(env, agent_cfg)
        rollout = LiveRollout(wrapped.unwrapped)
        robot = rollout.robot
        origins = wrapped.unwrapped.scene.env_origins
        origins = origins if isinstance(origins, torch.Tensor) else wp.to_torch(origins)
        print(f'"cuda:0" : "{torch.cuda.get_device_name(0)}"', flush=True)
        step = wrapped.step
        def read_pose(count):
            root = robot.data.root_link_pose_w.torch[:count]
            angles = robot.data.joint_pos.torch[:count]
            # Newton transform quaternions are XYZW, MuJoCo reads WXYZ.
            return torch.cat((root[:, :3] - origins[:count], root[:, 6:7], root[:, 3:6], angles), dim=1)

        def capture(actions):
            result = step(actions)
            rollout.publish(read_pose)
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
