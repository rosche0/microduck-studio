"""Run the lift with the native Simula button and optionally record its viewport."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path
from time import perf_counter

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from desktop.main import Studio
from models.paths import RUNS
from simulation.lift_layout import LIFT_SCENE
from simulation.lift_trial import LiftTrial
from simulation.policies import CONTROL_HZ
from simulation.verify_lift import write_trace
from tests.verify_course_desktop import grab_frame


FPS = 25
VIDEO = "Microduck-Studio-Presa-e-sollevamento.mp4"


def live(studio: Studio, out: Path) -> LiftTrial:
    assert studio.lift_button.isVisible() and studio.twin.scene_name == "becco"
    studio.lift_button.click()
    trial = studio.motion_trial
    assert isinstance(trial, LiftTrial) and studio.twin.scene_name == LIFT_SCENE and studio.running
    assert not studio.lift_button.isEnabled() and not studio.course_button.isEnabled()
    QTest.qWait(120)
    studio.play_button.click()
    tick = trial.tick
    QTest.qWait(140)
    assert "in pausa" in studio.trial_status.text() and trial.tick == tick
    studio.play_button.click()
    deadline = perf_counter() + 25
    phases = set()
    while trial.result is None:
        assert studio.running and perf_counter() < deadline, studio.message.text()
        QTest.qWait(20)
        phases.add(trial.phase)
    assert {"approach", "grip", "lift", "hold"} <= phases
    assert trial.result.passed and not studio.running and studio.lift_button.isEnabled(), trial.result
    QTest.qWait(120)
    assert "Oggetto sollevato e trattenuto" in studio.trial_status.text()
    assert studio.grab().save(str(out / "presa.png"))
    return trial


def record(app: QApplication, studio: Studio, out: Path) -> dict:
    import av

    studio.timer.stop()
    studio.frame_timer.stop()
    studio.reset()
    first = grab_frame(studio, app)
    video = out / VIDEO
    with av.open(str(video), mode="w", options={"movflags": "+faststart"}) as file:
        stream = file.add_stream("libx264", rate=FPS)
        stream.height, stream.width = first.shape[:2]
        stream.pix_fmt = "yuv420p"
        stream.options = {"preset": "veryfast", "crf": "19"}

        def append(rgb) -> None:
            for packet in stream.encode(av.VideoFrame.from_ndarray(rgb, format="rgb24")):
                file.mux(packet)

        for _ in range(FPS):
            append(first)
        studio.lift_button.click()
        trial = studio.motion_trial
        assert isinstance(trial, LiftTrial) and studio.running
        while trial.result is None:
            studio.simulate_step()
            if trial.tick % (CONTROL_HZ // FPS) == 0 or trial.result is not None:
                last = grab_frame(studio, app)
                append(last)
        assert trial.result.passed
        for _ in range(FPS * 2):
            append(last)
        for packet in stream.encode(None):
            file.mux(packet)
    write_trace(trial, out / "video-trajectory.csv")
    with av.open(str(video)) as file:
        stream = file.streams.video[0]
        frames = sum(1 for _ in file.decode(stream))
        assert stream.codec_context.name == "h264" and stream.average_rate == FPS
        assert frames >= (trial.result.duration_s + 2.9) * FPS
        return {"file": VIDEO, "width": stream.width, "height": stream.height, "fps": FPS,
                "frames": frames, "duration_s": frames / FPS, "run": asdict(trial.result)}


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=RUNS / "desktop-lift")
    cli.add_argument("--video", action="store_true")
    args = cli.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    studio = Studio()
    try:
        studio.resize(1536, 864)
        studio.show()
        studio.navigate("Gemello digitale")
        QTest.qWait(150)
        trial = live(studio, out)
        report = {"renderer": studio.viewport.renderer_name, "live": asdict(trial.result)}
        if args.video:
            report["video"] = record(app, studio, out)
            assert report["video"]["run"] == report["live"]
        (out / "desktop-lift.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Presa e sollevamento verificati in Simula. {out}")
    finally:
        studio.close()
        app.processEvents()


if __name__ == "__main__":
    main()
