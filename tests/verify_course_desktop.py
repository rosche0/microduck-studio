"""Verify the Qt course controls and optionally record the real Studio window."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from desktop.main import Studio
from models.paths import RUNS
from simulation.course_layout import COURSE_SCENE, OBSTACLES
from simulation.course_trial import CourseTrial
from simulation.policies import CONTROL_HZ
from simulation.verify_course import DEMO_SEED, write_trace


FPS = 25
VIDEO_NAME = "Microduck-Studio-Percorso-a-ostacoli.mp4"


def assert_result(trial: CourseTrial) -> None:
    result = trial.result
    assert result is not None and result.arrived and not result.issues, result
    assert len(result.pushes) == 3 and result.falls == len(result.recoveries) > 0
    assert len(result.contacted) == len(result.crossed) == len(OBSTACLES)


def verify_live(studio: Studio, out: Path) -> CourseTrial:
    assert studio.twin.scene_name == "becco" and studio.course_button.isVisible()
    studio.course_seed.setValue(DEMO_SEED)
    studio.course_button.click()
    trial = studio.motion_trial
    assert isinstance(trial, CourseTrial) and studio.running and studio.course_controls.isVisible()
    assert studio.twin.scene_name == COURSE_SCENE and not studio.course_seed.isEnabled()
    assert not studio.push_button.isEnabled() and not studio.getup_button.isEnabled()
    QTest.qWait(100)
    studio.play_button.click()
    paused_tick = trial.tick
    QTest.qWait(140)
    assert paused_tick == trial.tick and "in pausa" in studio.trial_status.text()
    studio.play_button.click()
    phases = set()
    deadline = perf_counter() + 35
    while trial.result is None:
        assert studio.running and perf_counter() < deadline, studio.message.text()
        QTest.qWait(20)
        phases.add(trial.phase)
        if trial.phase == "rise" and not (out / "caduta.png").exists():
            assert studio.grab().save(str(out / "caduta.png"))
    assert_result(trial)
    assert {"walk", "push", "rise", "resume"} <= phases, phases
    assert not studio.running and studio.course_button.isEnabled()
    QTest.qWait(120)
    assert "Traguardo raggiunto" in studio.trial_status.text()
    assert studio.grab().save(str(out / "traguardo.png"))
    return trial


def grab_frame(studio: Studio, app: QApplication) -> np.ndarray:
    trial = studio.motion_trial
    arrow = trial.direction if trial is not None and trial.phase == "push" else None
    studio.viewport.render(studio.twin.data, push_direction=arrow)
    studio.refresh_view_details()
    app.processEvents()
    image = studio.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
    width, height = image.width() & ~1, image.height() & ~1
    line_bytes = image.bytesPerLine()
    return np.frombuffer(image.constBits(), dtype=np.uint8).reshape(image.height(), line_bytes)[
        :height, :width * 3].reshape(height, width, 3).copy()


def record(app: QApplication, studio: Studio, out: Path) -> dict:
    import av

    studio.timer.stop()
    studio.frame_timer.stop()
    studio.reset()
    studio.course_seed.setValue(DEMO_SEED)
    studio.course_overview.click()
    assert not studio.viewport.follow and studio.course_overview.isChecked()
    app.processEvents()
    first = grab_frame(studio, app)
    assert studio.grab().save(str(out / "vista-completa.png"))
    path = out / VIDEO_NAME
    with av.open(str(path), mode="w", options={"movflags": "+faststart"}) as file:
        stream = file.add_stream("libx264", rate=FPS)
        stream.height, stream.width = first.shape[:2]
        stream.pix_fmt = "yuv420p"
        stream.options = {"preset": "veryfast", "crf": "19"}

        def append(rgb: np.ndarray) -> None:
            for packet in stream.encode(av.VideoFrame.from_ndarray(rgb, format="rgb24")):
                file.mux(packet)

        for _ in range(FPS):
            append(first)
        studio.course_button.click()
        trial = studio.motion_trial
        assert isinstance(trial, CourseTrial) and studio.running and studio.viewport.follow
        append(grab_frame(studio, app))
        while trial.result is None:
            studio.simulate_step()
            if trial.tick % (CONTROL_HZ // FPS) == 0 or trial.result is not None:
                last = grab_frame(studio, app)
                append(last)
        assert_result(trial)
        for _ in range(FPS * 2):
            append(last)
        for packet in stream.encode(None):
            file.mux(packet)
    write_trace(trial, out / "video-trajectory.csv")

    with av.open(str(path)) as clip:
        stream = clip.streams.video[0]
        frames = sum(1 for _ in clip.decode(stream))
        assert stream.codec_context.name == "h264" and stream.average_rate == FPS
        assert frames >= (trial.result.duration_s + 2.9) * FPS
        return {
            "file": path.name, "width": stream.width, "height": stream.height,
            "fps": FPS, "frames": frames, "duration_s": frames / FPS, "run": asdict(trial.result),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=RUNS / "desktop-obstacle-course")
    parser.add_argument("--video", action="store_true")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    studio = Studio()
    try:
        studio.resize(1536, 864)
        studio.show()
        studio.navigate("Gemello digitale")
        QTest.qWait(120)
        trial = verify_live(studio, out)
        report = {"live_course": asdict(trial.result)}
        if args.video:
            report["video"] = record(app, studio, out)
            assert report["video"]["run"] == report["live_course"]
        (out / "desktop-course.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n",
                                                  encoding="utf-8")
        print(f"Percorso in Simula verificato. {out}")
    finally:
        studio.close()
        app.processEvents()


if __name__ == "__main__":
    main()
