"""Publish measured poses while the pinned mjlab trainer runs."""

import sys

from mjlab.envs import ManagerBasedRlEnv
from mjlab.scripts import train
import torch

from training.checkpoint_stop import attach_checkpoint_stop
from training.live_events import LiveRollout


class LiveTrainingEnv(ManagerBasedRlEnv):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rollout = LiveRollout(self)

    def step(self, action):
        result = super().step(action)
        self.rollout.publish(self.read_pose)
        return result

    def read_pose(self, count):
        robot = self.rollout.robot
        root = robot.data.root_link_pose_w[:count]
        return torch.cat((root[:, :3] - self.scene.env_origins[:count], root[:, 3:],
                          robot.data.joint_pos[:count]), dim=1)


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
