"""Observe pinned backend events without changing random draws, resets or training actions."""

from functools import wraps
from time import monotonic

import torch

from training.pose_stream import EVENTS, MAX_PREVIEW_WORLDS, encode_batch


class LiveRollout:
    def __init__(self, env) -> None:
        self.env = env
        self.robot = env.scene["robot"]
        self.count = min(MAX_PREVIEW_WORLDS, env.num_envs)
        self.events = torch.zeros((env.num_envs, len(EVENTS)), dtype=torch.float32, device=env.device)
        self.next_frame = 0.0
        self.enabled = True
        self.track_resets()
        names = env.event_manager.active_terms.get("interval", [])
        self.push_terms = tuple(name for name in ("push_robot", "topple_push") if name in names)
        for name in self.push_terms:
            config = env.event_manager.get_term_cfg(name)
            config.func = self.track_push(config.func)
        print(f"[Studio] Eventi di spinta osservati: {', '.join(self.push_terms) or 'nessuno'}", flush=True)

    def track_resets(self) -> None:
        reset = self.env._reset_idx

        def capture(env_ids):
            step = self.env.common_step_counter
            if self.enabled and step:
                try:
                    # Both backends set these masks before calling _reset_idx.
                    timeout = self.env.reset_time_outs[env_ids] & ~self.env.reset_terminated[env_ids]
                    self.events[env_ids, 0] += ~timeout
                    self.events[env_ids, 1] += timeout
                    self.events[env_ids, 3] = step
                    self.events[env_ids, 5] = timeout.to(self.events.dtype)
                except (AttributeError, IndexError, RuntimeError, TypeError) as exc:
                    self.disable(exc)
            return reset(env_ids)

        self.env._reset_idx = capture

    def track_push(self, push):
        @wraps(push)
        def capture(env, ids, **kwargs):
            result = push(env, ids, **kwargs)
            if self.enabled:
                try:
                    world = slice(None) if ids is None else ids
                    self.events[world, 2] += 1
                    self.events[world, 4] = env.common_step_counter
                except (IndexError, RuntimeError, TypeError) as exc:
                    self.disable(exc)
            return result

        return capture

    def publish(self, read_pose) -> None:
        now = monotonic()
        if not self.enabled or now < self.next_frame:
            return
        try:
            pose = read_pose(self.count)
            rows = torch.cat((pose, self.events[:self.count]), dim=1).detach().cpu().numpy()
            print(encode_batch(self.env.common_step_counter, self.env.num_envs, self.robot.joint_names, rows),
                  flush=True)
        except (AttributeError, IndexError, RuntimeError, ValueError, TypeError) as exc:
            self.disable(exc)
        self.next_frame = monotonic() + 0.10

    def disable(self, error: Exception) -> None:
        self.enabled = False
        print(f"[Studio] Flusso pose interrotto. {error}", flush=True)
