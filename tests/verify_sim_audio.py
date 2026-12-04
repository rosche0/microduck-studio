"""Verify an actual Pollen call at the Windows audio endpoint."""

import argparse
import ctypes as c
from io import BytesIO
import json
from pathlib import Path
from time import perf_counter
from uuid import UUID
import wave

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
import sounddevice as sd

from ai.sounds import Cue, clip
from desktop.main import Studio
from models.paths import RUNS


def checked(result: int) -> None:
    if result < 0:
        raise OSError(f"Core Audio · HRESULT {result & 0xFFFFFFFF:08X}")


def guid(text: str):
    return (c.c_byte * 16).from_buffer_copy(UUID(text).bytes_le)


def com_call(instance, index, return_type, types, *args):
    table = c.cast(instance, c.POINTER(c.POINTER(c.c_void_p))).contents
    function = c.WINFUNCTYPE(return_type, c.c_void_p, *types)(table[index])
    return function(instance, *args)


class Endpoint:
    def __init__(self) -> None:
        self.api = c.windll.ole32
        self.initialized = self.api.CoInitializeEx(None, 2) >= 0
        cast_pointer = c.POINTER(c.c_void_p)
        enumerator, self.device = c.c_void_p(), c.c_void_p()
        clsid = guid("BCDE0395-E52F-467C-8E3D-C4579291692E")
        iid = guid("A95664D2-9614-4F35-A746-DE8DB63617E6")
        checked(self.api.CoCreateInstance(c.byref(clsid), None, 1, c.byref(iid), c.byref(enumerator)))
        try:
            checked(com_call(enumerator, 4, c.c_long, (c.c_int, c.c_int, cast_pointer),
                             0, 0, c.byref(self.device)))
        finally:
            com_call(enumerator, 2, c.c_ulong, ())
        self.meter = self.activate("C02216F6-8C67-4B5B-9D00-D008E73E0064")
        self.volume = self.activate("5CDF2C82-841E-4546-9722-0CF74078229A")

    def activate(self, iid: str):
        interface = c.c_void_p()
        checked(com_call(self.device, 3, c.c_long, (c.c_void_p, c.c_uint32, c.c_void_p, c.POINTER(c.c_void_p)),
                         c.byref(guid(iid)), 23, None, c.byref(interface)))
        return interface

    def peak(self) -> float:
        peak = c.c_float()
        checked(com_call(self.meter, 3, c.c_long, (c.POINTER(c.c_float),), c.byref(peak)))
        return peak.value

    def settings(self) -> tuple[bool, float]:
        muted, level = c.c_int(), c.c_float()
        checked(com_call(self.volume, 15, c.c_long, (c.POINTER(c.c_int),), c.byref(muted)))
        checked(com_call(self.volume, 9, c.c_long, (c.POINTER(c.c_float),), c.byref(level)))
        return bool(muted.value), level.value

    def close(self) -> None:
        for pointer in (self.volume, self.meter, self.device):
            com_call(pointer, 2, c.c_ulong, ())
        if self.initialized:
            self.api.CoUninitialize()


def run(studio: Studio, endpoint: Endpoint) -> dict:
    studio.group_buttons["Simula"].click()
    studio.sim_audio_button.setChecked(True)
    played = []
    errors = []
    studio.sim_audio.playback.connect(lambda cue, count: played.append((cue, count)))
    studio.sim_audio.failure.connect(errors.append)
    baseline = []
    for _ in range(10):
        baseline.append(endpoint.peak())
        QTest.qWait(15)

    studio.emotions.pet.trigger()
    studio.simulate_step()
    limit = perf_counter() + 8
    peaks = []
    while not played:
        assert not errors and perf_counter() < limit, errors
        peaks.append(endpoint.peak())
        QTest.qWait(15)
    for _ in range(10):
        peaks.append(endpoint.peak())
        QTest.qWait(15)
    with wave.open(BytesIO(clip(Cue.HAPPY))) as wav:
        frames = wav.getnframes()
    assert played == [(Cue.HAPPY.value, frames)]
    muted, volume = endpoint.settings()
    assert max(peaks) > .005, (peaks, muted, volume)
    studio.sim_audio_button.setChecked(False)
    studio.emotions.attention.trigger()
    studio.simulate_step()
    QTest.qWait(250)
    assert not studio.life_panel.audio.enabled and len(played) == 1
    return {"event": "carezza", "cue": Cue.HAPPY.value, "frames": frames,
            "device": sd.query_devices(kind="output")["name"], "baseline_peak": max(baseline),
            "endpoint_peak_during_playback": max(peaks), "endpoint_muted": muted,
            "endpoint_volume": volume, "mute_button_verified": True}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=RUNS / "sim-audio")
    output = parser.parse_args().out.resolve()
    output.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    endpoint = Endpoint()
    studio = Studio()
    try:
        studio.resize(1120, 750)
        studio.show()
        studio.timer.stop()
        studio.frame_timer.stop()
        QTest.qWait(70)
        report = run(studio, endpoint)
        (output / "verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2))
    finally:
        studio.close()
        endpoint.close()
        app.processEvents()


if __name__ == "__main__":
    main()
