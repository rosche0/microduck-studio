"""Play the checked Pollen calls without blocking the simulator."""

import os
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Event
from time import monotonic

from PySide6.QtCore import QObject, QSignalBlocker, Signal, Slot
from PySide6.QtWidgets import QPushButton

from ai.sounds import Cue, clip
from ai.vita_sounds import clip as vita_clip
from ai.voice import play
from simulation.expressions import Emotion
from simulation.life_traits import PRIORITY, Vocalization


REACTION_SOUND = {
    Emotion.HAPPY: Cue.HAPPY,
    Emotion.CURIOUS: Cue.CURIOUS,
    Emotion.SCARED: Cue.ERROR,
    Emotion.OFFENDED: Cue.ERROR,
    Emotion.BORED: Cue.CURIOUS,
}


class SimulationAudio(QObject):
    playback = Signal(str, int)
    failure = Signal(str)
    _completed = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.enabled = os.getenv("MICRODUCK_DISABLE_SIM_SOUND") != "1"
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="microduck-suoni")
        self.active: Future | None = None
        self.cancel = Event()
        self.pending: tuple[Cue | Vocalization, float] | None = None
        self.buttons: list[QPushButton] = []
        self._completed.connect(self.finish)

    def button(self) -> QPushButton:
        control = QPushButton("Suoni")
        control.setCheckable(True)
        control.setAccessibleName("Versi nella simulazione")
        control.setToolTip("Attiva o disattiva i versi del paperotto.")
        control.setChecked(self.enabled)
        control.toggled.connect(self.set_enabled)
        self.buttons.append(control)
        return control

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled
        for control in self.buttons:
            with QSignalBlocker(control):
                control.setChecked(enabled)
        if not enabled:
            self.stop()

    @staticmethod
    def priority(cue: Cue | Vocalization) -> int:
        return PRIORITY[cue.call] if isinstance(cue, Vocalization) else 5

    def offer(self, cue: Cue | Vocalization | None) -> None:
        if not self.enabled or cue is None:
            return
        if self.active is not None:
            now = monotonic()
            if (self.pending is None or now - self.pending[1] > 1.3
                    or self.priority(cue) >= self.priority(self.pending[0])):
                self.pending = cue, now
            return
        self.cancel = Event()
        cancel = self.cancel

        def play_call() -> tuple[str, int]:
            if isinstance(cue, Vocalization):
                return cue.call.value, play(vita_clip(cue), cancel, gain=cue.volume)
            return cue.value, play(clip(cue), cancel, gain=.55)

        self.active = self.pool.submit(play_call)
        self.active.add_done_callback(self._completed.emit)

    @Slot(object)
    def finish(self, future: Future) -> None:
        if future is not self.active:
            return
        self.active = None
        try:
            playback = future.result()
            if not self.cancel.is_set():
                self.playback.emit(*playback)
        except Exception as exc:
            self.pending = None
            for control in self.buttons:
                control.setToolTip(f"Uscita audio non disponibile. {exc}")
            self.failure.emit(str(exc))
        pending, self.pending = self.pending, None
        if pending is not None and monotonic() - pending[1] <= 1.3:
            self.offer(pending[0])

    def stop(self) -> None:
        self.pending = None
        self.cancel.set()

    def close(self) -> None:
        self.enabled = False
        self.stop()
        self.pool.shutdown(wait=True, cancel_futures=True)
