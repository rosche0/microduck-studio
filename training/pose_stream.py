"""Compact snapshots of the actual PPO rollout, with episode and disturbance markers."""

from base64 import b64decode, b64encode
from dataclasses import dataclass
import json

import numpy as np


FRAME_PREFIX = "@microduck.pose "
PREVIEW_COUNTS = (1, 4, 32, 64, 128)
MAX_PREVIEW_WORLDS = PREVIEW_COUNTS[-1]
EVENTS = ("terminations", "timeouts", "pushes", "reset_step", "push_step", "reset_timeout")


@dataclass(frozen=True)
class PoseBatch:
    step: int
    environments: int
    joint_names: tuple[str, ...]
    rows: np.ndarray

    def __len__(self) -> int:
        return len(self.rows)

    def sample(self, index: int) -> dict:
        row = self.rows[index]
        end = 7 + len(self.joint_names)
        return {"root": row[:7], "joints": dict(zip(self.joint_names, row[7:end], strict=True)),
                "events": dict(zip(EVENTS, map(int, row[end:]), strict=True))}


def encode_batch(step: int, environments: int, names, rows: np.ndarray) -> str:
    rows = np.ascontiguousarray(rows, dtype="<f4")
    frame = {"v": 2, "step": step, "environments": environments, "joint_names": list(names),
             "count": len(rows), "pose_f32": b64encode(rows.tobytes()).decode("ascii")}
    return FRAME_PREFIX + json.dumps(frame, separators=(",", ":"))


def decode_frame(payload: dict) -> PoseBatch | dict:
    if "v" not in payload:
        return payload  # Logs from earlier Studio versions.
    if payload["v"] != 2:
        raise ValueError("Versione del flusso di pose PPO non supportata.")
    names = tuple(payload["joint_names"])
    count, environments, step = payload["count"], payload["environments"], payload["step"]
    if (type(count) is not int or type(environments) is not int or type(step) is not int or step < 1
            or not 1 <= count <= min(environments, MAX_PREVIEW_WORLDS)
            or not 1 <= len(names) <= 64 or not all(isinstance(name, str) for name in names)
            or len(set(names)) != len(names)):
        raise ValueError("Intestazione del flusso di pose PPO non valida.")
    packed = b64decode(payload["pose_f32"], validate=True)
    rows = np.frombuffer(packed, dtype="<f4").reshape(count, 7 + len(names) + len(EVENTS))
    if not np.isfinite(rows).all():
        raise ValueError("Il simulatore ha emesso una posa PPO non finita.")
    return PoseBatch(step, environments, names, rows)
