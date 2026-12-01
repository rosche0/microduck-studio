"""Publish the first actual environment's pose while the pinned mjlab trainer runs."""

import json
import sys
from time import monotonic

from mjlab.envs import ManagerBasedRlEnv
from mjlab.scripts import train
import torch

from training.progress import FRAME_PREFIX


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
                root = robot.data.root_link_pose_w[0]
                position = root[:3] - self.scene.env_origins[0]
                angles = robot.data.joint_pos[0]
                pose = torch.cat((position, root[3:], angles)).detach().cpu().tolist()
                frame = {"step": self.common_step_counter, "environments": self.num_envs,
                         "root": pose[:7], "joints": dict(zip(robot.joint_names, pose[7:], strict=True))}
                print(FRAME_PREFIX + json.dumps(frame, separators=(",", ":"), allow_nan=False), flush=True)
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
    train.main()
