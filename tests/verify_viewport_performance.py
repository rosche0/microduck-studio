"""Measure the native Qt viewport and physics clocks on the current GPU."""

import argparse
import json
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import mujoco as mj
import numpy as np
from OpenGL.GL import GL_RENDERER, GL_VENDOR, glGetString
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QApplication

from desktop.main import Studio


def timings(values) -> dict:
    return {"samples": len(values), "p50": float(np.median(values)),
            "p95": float(np.percentile(values, 95)), "max": float(max(values))}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=8)
    parser.add_argument("--min-fps", type=float, default=0)
    parser.add_argument("--max-pose-jumps", type=int)
    parser.add_argument("--expect-renderer", default="")
    parser.add_argument("--out", type=Path, default=Path("runs/reference/desktop-performance.json"))
    args = parser.parse_args()
    if not 2 <= args.seconds <= 60:
        parser.error("Usare fra 2 e 60 secondi.")

    app = QApplication([])
    studio = Studio()
    studio.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    studio.show()
    studio.navigate("Gemello digitale")
    renderer = studio.viewport.renderer
    renderer._gl_context.make_current()
    gpu = {"vendor": glGetString(GL_VENDOR).decode(), "renderer": glGetString(GL_RENDERER).decode()}
    report = {"gpu": gpu, "scene": studio.twin.scene_name, "viewport_px": [renderer.width, renderer.height],
              "msaa_samples": studio.twin.model.vis.quality.offsamples, "monitor_hz": studio.screen().refreshRate()}
    series = {key: [] for key in ("physics", "viewport", "mjr_render", "read_pixels")}
    frames = []

    def timed(fn, key):
        def run(*values, **kwargs):
            now = perf_counter()
            result = fn(*values, **kwargs)
            series[key].append((perf_counter() - now) * 1000)
            if key == "viewport":
                frames.append((now, values[0].time))
            return result
        return run

    def finish() -> None:
        report["elapsed_s"] = perf_counter() - report.pop("started_wall_s")
        report["sim_s"] = studio.twin.data.time - report.pop("started_sim_s")
        studio.close()
        app.quit()

    def start() -> None:
        for values in series.values():
            values.clear()
        frames.clear()
        studio.walk()
        report["started_wall_s"] = perf_counter()
        report["started_sim_s"] = studio.twin.data.time
        QTimer.singleShot(round(1000 * args.seconds), finish)

    with (
        patch.object(studio.twin, "step", timed(studio.twin.step, "physics")),
        patch.object(studio.viewport, "render", timed(studio.viewport.render, "viewport")),
        patch.object(mj, "mjr_render", timed(mj.mjr_render, "mjr_render")),
        patch.object(mj, "mjr_readPixels", timed(mj.mjr_readPixels, "read_pixels")),
    ):
        QTimer.singleShot(500, start)
        app.exec()

    if len(frames) < 2 or not series["physics"]:
        raise SystemExit("Nessun movimento o rendering sufficiente per la misura.")
    report["fps"] = len(frames) / report["elapsed_s"]
    report["sim_ratio"] = report["sim_s"] / report["elapsed_s"]
    wall, poses = np.asarray(frames).T
    pose_spacing = 1000 * np.diff(poses)
    report["duplicate_poses"] = int(np.sum(np.abs(pose_spacing) < 0.001))
    report["step_jumps_gt30ms"] = int(np.sum(pose_spacing > 30))
    report["timings_ms"] = {key: timings(values) for key, values in series.items()}
    report["timings_ms"]["frame_spacing"] = timings(1000 * np.diff(wall))
    report["timings_ms"]["pose_spacing"] = timings(pose_spacing)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{gpu['renderer']} | {report['fps']:.1f} fps, tempo simulato {report['sim_ratio']:.3f}x | "
          f"{report['duplicate_poses']} pose ripetute, {report['step_jumps_gt30ms']} salti oltre 30 ms")
    if (args.expect_renderer.casefold() not in gpu["renderer"].casefold()
            or report["fps"] < args.min_fps or report["sim_ratio"] < 0.95
            or (args.max_pose_jumps is not None and report["step_jumps_gt30ms"] > args.max_pose_jumps)):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
