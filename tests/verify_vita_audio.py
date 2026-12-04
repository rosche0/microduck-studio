"""Measure Vita's autonomous calls at the Windows speaker output."""

import argparse
from collections import Counter
import json
from pathlib import Path
from time import perf_counter

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
import sounddevice as sd

from desktop.main import Studio
from models.paths import RUNS
from simulation.life_traits import Call, Character, PlayEventKind
from tests.verify_sim_audio import Endpoint


def verify(studio: Studio, endpoint: Endpoint, output: Path) -> dict:
    studio.group_buttons["Simula"].click()
    studio.page_buttons["Vita"].click()
    panel = studio.life_panel
    control = next(button for button in studio.sim_audio.buttons if button.isVisible() and button.text() == "Suoni")
    control.setChecked(False)
    played = []
    errors = []
    studio.sim_audio.playback.connect(lambda cue, count: played.append((cue, count)))
    studio.sim_audio.failure.connect(errors.append)
    baseline = []
    for _ in range(10):
        baseline.append(endpoint.peak())
        QTest.qWait(15)

    required = {Call.HELLO, Call.REPLY, Call.WALK, Call.INVITE, Call.PLAY}
    control.click()
    started = perf_counter()
    samples = []
    screenshot = False
    audible = set()
    while not (required <= audible and panel.life.world.data.time >= 12):
        assert studio.sim_audio.enabled and not errors and perf_counter() - started < 34, (played, errors)
        samples.append(endpoint.peak())
        if not screenshot and any(item.kind is PlayEventKind.CHASE for item in panel.life.play_events):
            panel.refresh_status()
            panel.present(perf_counter(), force=True)
            QTest.qWait(35)
            screenshot = studio.grab().save(str(output / "rincorsa.png"))
        audible = {name for name, frames in played if frames}
        QTest.qWait(14)

    assert screenshot and panel.people.isVisible()
    assert all(character.value in panel.people.item(i).text() for i, character in enumerate(Character))
    control.click()
    drain_deadline = perf_counter() + 2.0
    while studio.sim_audio.active is not None:
        assert perf_counter() < drain_deadline, "Il verso in corso non si è fermato."
        QTest.qWait(15)
    count = len(played)
    last_call = panel.life.vocalizations[-1]
    deadline = perf_counter() + 5.0
    while panel.life.vocalizations[-1] is last_call:
        assert perf_counter() < deadline
        QTest.qWait(18)
    QTest.qWait(400)
    assert not studio.sim_audio.enabled and len(played) == count and not errors, (played, errors)
    output_peak = max(samples)
    assert output_peak > max(.01, 2 * max(baseline)), output_peak
    muted, volume = endpoint.settings()
    return {"device": sd.query_devices(kind="output")["name"], "baseline_peak": max(baseline),
            "endpoint_peak_during_playback": output_peak, "endpoint_muted": muted, "endpoint_volume": volume,
            "clip_counts": dict(Counter(name for name, frames in played if frames)),
            "pcm_frames_sent": sum(frames for _, frames in played),
            "simulated_s": panel.life.world.data.time, "mute_button_verified": True,
            "renderer": panel.viewport.renderer_name}


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=RUNS / "vita-audio")
    output = cli.parse_args().out
    output.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    endpoint = Endpoint()
    studio = Studio()
    try:
        studio.resize(1200, 790)
        studio.show()
        report = verify(studio, endpoint, output)
        (output / "verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                   encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
    finally:
        studio.close()
        endpoint.close()
        app.processEvents()


if __name__ == "__main__":
    main()
