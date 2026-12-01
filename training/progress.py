"""Read metrics emitted by the pinned mjlab and RSL-RL trainer."""

from math import isfinite
import json
import re


ITERATION = re.compile(r"^Learning iteration (\d+)/(\d+)$")
GPU = re.compile(r'^"cuda:\d+"\s*:\s*"([^"]+)"')
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
METRICS = {"Total steps": ("steps", int), "Steps per second": ("steps_per_second", int),
           "Mean reward": ("reward", float)}
FRAME_PREFIX = "@microduck.pose "


class TrainingProgress:
    def __init__(self) -> None:
        self.pending = ""
        self.gpu = ""
        self.run_directory = ""
        self.current = None
        self.iterations: dict[int, dict] = {}
        self.frame: dict | None = None
        self.frames_received = 0

    def consume(self, chunk: str, *, finished: bool = False) -> str:
        lines = (self.pending + chunk).split("\n")
        self.pending = "" if finished else lines.pop()
        console = []
        for raw in lines:
            line = ANSI.sub("", raw).strip()
            if line.startswith(FRAME_PREFIX):
                try:
                    payload = json.loads(line[len(FRAME_PREFIX):])
                except json.JSONDecodeError:
                    continue
                if isinstance(payload, dict):
                    self.frame = payload
                    self.frames_received += 1
                continue
            console.append(raw)
            if line.startswith("[INFO] Logging experiment in directory: "):
                self.run_directory = line.removeprefix("[INFO] Logging experiment in directory: ")
            gpu = GPU.match(line)
            if gpu:
                self.gpu = gpu[1]
            iteration = ITERATION.fullmatch(line)
            if iteration:
                self.current = int(iteration[1])
                self.iterations[self.current] = {"iteration": self.current, "total_at_start": int(iteration[2])}
            key, separator, value = line.partition(":")
            if separator and key in METRICS and self.current is not None:
                name, convert = METRICS[key]
                try:
                    measurement = convert(value.strip())
                except ValueError:
                    continue
                if isfinite(measurement):
                    self.iterations[self.current][name] = measurement
        return "\n".join(console) + ("\n" if console else "")
