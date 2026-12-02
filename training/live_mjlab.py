"""Publish the first actual environment's pose while the pinned mjlab trainer runs."""

import sys
from time import monotonic

from mjlab.envs import ManagerBasedRlEnv
from mjlab.scripts import train
import torch

from training.checkpoint_stop import attach_checkpoint_stop
from training.progress import pose_packet


class LiveTrainingEnv(ManagerBasedRlEnv):
    next_frame = 0.0
    stream_enabled = True

    def step(self, action):
        result = super().step(action)
        now = monotonic()
        if self.stream_enabled and now >= self.next_frame:
            self.next_frame = now + 0.10
            try:
                robot = self.scene["robot"]
                count = min(4, self.num_envs)
                root = robot.data.root_link_pose_w[:count]
                position = root[:, :3] - self.scene.env_origins[:count]
                angles = robot.data.joint_pos[:count]
                poses = torch.cat((position, root[:, 3:], angles), dim=1).detach().cpu().tolist()
                print(pose_packet(self.common_step_counter, self.num_envs, robot.joint_names, poses), flush=True)
            except (RuntimeError, KeyError, ValueError) as exc:
                self.stream_enabled = False
                print(f"[Studio] Flusso pose interrotto: {exc}", flush=True)
        return result


if __name__ == "__main__":
    # Pollen's import hook recognizes the original train executable by name.
    if any(arg.split("=", 1)[0] == "--init-checkpoint" for arg in sys.argv[1:]):
        from mjlab_microduck.checkpoints import consume_init_flag, install_init_checkpoint_patch

        sys.argv[1:] = consume_init_flag(sys.argv[1:])
        install_init_checkpoint_patch()
    # The pinned train runner still owns configuration, reset, rollout and optimization.
    train.ManagerBasedRlEnv = LiveTrainingEnv
    registered_runner = train.load_runner_cls

    def local_runner(task_id):
        constructor = registered_runner(task_id) or train.MjlabOnPolicyRunner
        return lambda *args, **kwargs: attach_checkpoint_stop(constructor(*args, **kwargs))

    train.load_runner_cls = local_runner
    train.main()
