"""Read metrics emitted by the pinned mjlab and RSL-RL trainer."""

from math import isfinite
import json
import re

from training.checkpoint_stop import CHECKPOINT_PREFIX, STOPPED_PREFIX
from training.pose_stream import FRAME_PREFIX, PoseBatch, decode_frame

ITERATION = re.compile(r"^Learning iteration (\d+)/(\d+)$")
GPU = re.compile(r'^"cuda:\d+"\s*:\s*"([^"]+)"')
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
METRICS = {"Total steps": ("steps", int), "Steps per second": ("steps_per_second", int),
           "Mean reward": ("reward", float), "Mean episode length": ("episode_steps", float),
           "Metrics/base_velocity/error_vel_xy": ("velocity_error", float),
           "Metrics/twist/error_vel_xy": ("velocity_error", float)}
CHECKPOINT_NAME = re.compile(r"model_[0-9]+\.pt")
POSE_SAMPLES_IN_LOG = 220


def pose_packet(step: int, environments: int, joint_names, poses: list[list[float]]) -> str:
    samples = [{"root": row[:7], "joints": dict(zip(joint_names, row[7:], strict=True))} for row in poses]
    frame = {"step": step, "environments": environments, **samples[0], "samples": samples}
    return FRAME_PREFIX + json.dumps(frame, separators=(",", ":"), allow_nan=False)


class TrainingProgress:
    def __init__(self) -> None:
        self.pending = ""
        self.gpu = ""
        self.run_directory = ""
        self.current = None
        self.iterations: dict[int, dict] = {}
        self.frame: PoseBatch | dict | None = None
        self.frames_received = 0
        self.log_poses: list[str] = []
        self.stopped_checkpoint = ""
        self.saved_checkpoint = ""

    def consume(self, chunk: str, *, finished: bool = False) -> str:
        lines = (self.pending + chunk).split("\n")
        self.pending = "" if finished else lines.pop()
        console = []
        for raw in lines:
            line = ANSI.sub("", raw).strip()
            if line.startswith(FRAME_PREFIX):
                try:
                    payload = json.loads(line[len(FRAME_PREFIX):])
                    if not isinstance(payload, dict):
                        continue
                    frame = decode_frame(payload)
                except (KeyError, TypeError, ValueError):
                    continue
                self.frame = frame
                if self.frames_received < POSE_SAMPLES_IN_LOG:
                    self.log_poses.append(line)
                self.frames_received += 1
                continue
            console.append(raw)
            if line.startswith("[INFO] Logging experiment in directory: "):
                self.run_directory = line.removeprefix("[INFO] Logging experiment in directory: ")
            if line.startswith(STOPPED_PREFIX):
                self.stopped_checkpoint = line.removeprefix(STOPPED_PREFIX)
            if line.startswith(CHECKPOINT_PREFIX):
                name = line.removeprefix(CHECKPOINT_PREFIX)
                if CHECKPOINT_NAME.fullmatch(name):
                    self.saved_checkpoint = name
            gpu = GPU.match(line)
            if gpu:
                self.gpu = gpu[1]
            iteration = ITERATION.fullmatch(line)
            if iteration:
                self.current = int(iteration[1])
                self.iterations[self.current] = {"iteration": self.current, "total_at_start": int(iteration[2])}
            key, separator, value = line.partition(":")
            if separator and key == "ETA" and self.current is not None:
                eta = value.strip()
                if re.fullmatch(r"\d+:\d\d:\d\d", eta):
                    self.iterations[self.current]["eta"] = eta
            if separator and key in METRICS and self.current is not None:
                name, convert = METRICS[key]
                try:
                    measurement = convert(value.strip())
                except ValueError:
                    continue
                if isfinite(measurement):
                    self.iterations[self.current][name] = measurement
        return "\n".join(console) + ("\n" if console else "")
