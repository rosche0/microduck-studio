"""Verify the ten visual choices during a real 128-world CUDA session in Addestra."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from time import perf_counter
from zipfile import ZipFile

import mujoco as mj
import numpy as np
from PySide6.QtCore import QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from desktop.training_view import recent_event
from models.paths import RUNS
from tests.verify_long_training import await_condition, show_studio
from tests.verify_workspace import image_has_content
from training.pose_stream import PREVIEW_COUNTS, PoseBatch
from training.profiles import BENCHMARK_ENVS, ISAAC_TASK, STEPS_PER_ENV, VELSTAND_TASK


def verify_projection(view, preview, selected: int) -> float:
    twin = view.twin
    data = twin.data
    sample = preview.sample(selected or 0)
    np.testing.assert_array_equal(data.qpos[twin.root_q:twin.root_q + 7], sample["root"])
    np.testing.assert_array_equal(data.qpos[twin.qpos], [sample["joints"][name] for name in twin.names])
    expected = mj.MjData(twin.model)
    expected.qpos[:] = data.qpos
    mj.mj_fwdPosition(twin.model, expected)
    error = float(np.max(np.abs(data.geom_xpos - expected.geom_xpos)))
    assert error < 1e-10
    np.testing.assert_allclose(data.geom_xmat, expected.geom_xmat, atol=1e-10, rtol=0)
    assert twin.tick_count == 0
    return error


def examine_view(studio, count: int, layout: str, out: Path) -> dict:
    panel = studio.training
    view = panel.live_view
    selected = None if layout == "grid" and count > 1 else count - 1
    assert panel.preview_count.isVisible() and panel.preview_layout.isVisible()
    panel.preview_count.setCurrentIndex(panel.preview_count.findData(count))
    panel.preview_layout.setCurrentIndex(panel.preview_layout.findData(layout))
    if layout == "focus" and count > 1:
        assert panel.environment_choice.count() == count and panel.environment_choice.isVisible()
        panel.environment_choice.setCurrentIndex(panel.environment_choice.findData(count - 1))
    else:
        assert not panel.environment_choice.isVisible()
    since = perf_counter()
    await_condition(panel, lambda: view.drawn is not None and
                    (view.drawn.count, view.drawn.selected) == (count, selected), 8)
    first_ms = (perf_counter() - since) * 1000
    frame_times = []
    gaps = []
    previous = perf_counter()

    def heartbeat() -> None:
        nonlocal previous
        now = perf_counter()
        gaps.append((now - previous) * 1000)
        previous = now

    timer = QTimer()
    timer.setTimerType(Qt.TimerType.PreciseTimer)
    timer.timeout.connect(heartbeat)
    timer.start(16)
    start = perf_counter()
    first_step, last_seen = view.last_step, view.last_step
    try:
        while perf_counter() - start < 2.7:
            QTest.qWait(16)
            if view.last_step != last_seen:
                frame_times.append(perf_counter())
                last_seen = view.last_step
    finally:
        timer.stop()
    assert len(frame_times) >= 3 and view.last_step > first_step
    assert not panel.start_button.isEnabled() and "In diretta" in view.caption.text()
    # Between slices the scratch model can already contain a tile from the next
    # batch. Inspect the completed batch together with its displayed first pose.
    await_condition(panel, lambda: view.drawing is None, 5)
    preview = view.drawn
    assert isinstance(preview.frame, PoseBatch) and len(preview.frame) == 128
    images = view.grid.images if selected is None else [view.viewport.image]
    assert len(images) == (count if selected is None else 1) and all(map(image_has_content, images))
    distinct = len({sha256(image.constBits()).hexdigest() for image in images})
    assert distinct == len(images)
    if selected is None:
        assert view.grid.isVisible() and not view.viewport.isVisible()
        assert view.grid.events == [recent_event(preview.sample(i), preview.step) for i in range(count)]
    else:
        assert not view.grid.isVisible() and view.last_environment == selected + 1
        assert f"ambiente {selected + 1} di 128" in view.caption.text()
    error = verify_projection(view, preview, selected)
    if (count, layout) in {(128, "grid"), (128, "focus"), (4, "grid")}:
        assert studio.grab().save(str(out / f"{count}-{layout}.png"))
    assert len(gaps) >= 50
    return {"count": count, "layout": layout, "distinct_images": distinct, "selected": view.last_environment,
            "first_display_ms": first_ms, "frames_measured": len(frame_times),
            "fps": (len(frame_times) - 1) / (frame_times[-1] - frame_times[0]),
            "qt_heartbeat_p95_ms": float(np.percentile(gaps, 95)), "qt_heartbeat_max_ms": max(gaps),
            "joint_projection_max_m": error, "ppo_step_first": first_step, "ppo_step_last": view.last_step}


def verify_session(task: str, out: Path) -> dict:
    studio = show_studio(task)
    panel = studio.training
    try:
        assert panel.profiles.currentData() == "lunga" and panel.iterations.value() == 2000
        panel.iterations.setValue(51)
        # Match the diagnostic Pollen run and exercise a cold start in Newton.
        panel.pollen_start.setChecked(task == VELSTAND_TASK)
        panel.start_button.click()
        await_condition(panel, lambda: (panel.live_view.frames_shown >= 2 and panel.progress.iterations)
                        or panel.start_button.isEnabled(), 180)
        assert not panel.start_button.isEnabled(), panel.log.toPlainText()[-3000:]
        renderer = panel.live_view.viewport.renderer_name
        assert "RTX 4050" in renderer and "RTX 4050" in panel.progress.gpu
        baseline_status = panel.progress_bar.maximum()
        rows = [examine_view(studio, count, layout, out) for layout in ("grid", "focus")
                for count in PREVIEW_COUNTS]
        (out / "view-modes.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
        assert panel.requested_envs == BENCHMARK_ENVS and panel.progress_bar.maximum() == baseline_status

        # Once the viewport is hidden, the background session still sends real poses.
        studio.group_buttons["Guida"].click()
        hidden_images, hidden_step = panel.live_view.frames_shown, panel.progress.frame.step
        await_condition(panel, lambda: panel.progress.frame.step > hidden_step, 8)
        assert panel.live_view.frames_shown == hidden_images
        studio.group_buttons["Addestra"].click()
        await_condition(panel, lambda: panel.live_view.last_step > hidden_step, 8)
        assert panel.live_view.last_environment == BENCHMARK_ENVS

        # Keep the densest view active through the final checkpoint.
        view = panel.live_view
        panel.preview_layout.setCurrentIndex(panel.preview_layout.findData("grid"))
        await_condition(panel, lambda: view.drawn is not None and
                        view.drawn.selected is None and view.grid.isVisible(), 8)
        start_iteration = len(panel.progress.iterations)
        await_condition(panel, panel.start_button.isEnabled, 310)
        deadline = perf_counter() + 8
        while (view.drawn is None or view.drawn.selected is not None or view.last_step != panel.progress.frame.step
               or not view.grid.isVisible()):
            assert perf_counter() < deadline, (view.caption.text(), view.last_step, view.ended,
                                               len(view.grid.images), panel.preview_layout.currentData())
            QTest.qWait(16)
        assert panel.status.text() == "Addestramento completato", panel.log.toPlainText()[-3000:]
        assert len(view.grid.images) == 128 and "Ultima posa ricevuta" in view.caption.text(), (
            len(view.grid.images), view.caption.text(), view.ended)
        iterations = list(panel.progress.iterations.values())
        assert len(iterations) == 51 and iterations[-1]["steps"] == 51 * BENCHMARK_ENVS * STEPS_PER_ENV
        checkpoint = panel.last_checkpoint
        assert checkpoint.name == "model_50.pt"
        with ZipFile(checkpoint) as archive:
            assert sum("/data/" in name for name in archive.namelist()) > 10
        dense = iterations[start_iteration + 1:]
        assert len(dense) >= 10, start_iteration
        frame = panel.progress.frame
        event_totals = np.sum(frame.rows[:, 7 + len(frame.joint_names):7 + len(frame.joint_names) + 3], axis=0)
        return {"task": task, "cuda": panel.progress.gpu, "renderer": renderer, "environments": BENCHMARK_ENVS,
                "iterations": len(iterations), "ppo_steps": iterations[-1]["steps"], "view_modes": rows,
                "transmitted_frames": panel.progress.frames_received, "rendered_frames": panel.live_view.frames_shown,
                "median_steps_s_excluding_first_5": median(i["steps_per_second"] for i in iterations[5:]),
                "median_steps_s_128_grid": median(i["steps_per_second"] for i in dense),
                "updates_in_128_grid_measurement": len(dense), "checkpoint": checkpoint.name,
                "checkpoint_sha256": sha256(checkpoint.read_bytes()).hexdigest(),
                "last_pose_event_counts": dict(zip(("terminations", "timeouts", "pushes"),
                                                    map(int, event_totals), strict=True))}
    finally:
        if not panel.start_button.isEnabled():
            panel.request_stop()
            await_condition(panel, panel.start_button.isEnabled, 260)
        studio.close()


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=RUNS / "training-preview")
    cli.add_argument("--engine", choices=("pollen", "newton", "both"), default="both")
    args = cli.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    result = {}
    for engine, task in (("pollen", VELSTAND_TASK), ("newton", ISAAC_TASK)):
        if args.engine not in {engine, "both"}:
            continue
        out = args.out / engine
        out.mkdir(exist_ok=True)
        result[engine] = verify_session(task, out)
        (args.out / "preview.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({engine: result[engine]}), flush=True)
        app.processEvents()


if __name__ == "__main__":
    main()
