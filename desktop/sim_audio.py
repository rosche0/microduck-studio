"""Play the checked Pollen calls without blocking the simulator."""

import os
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Event

from PySide6.QtCore import QObject, QSignalBlocker, Signal, Slot
from PySide6.QtWidgets import QPushButton

from ai.sounds import Cue, clip
from ai.voice import play
from simulation.expressions import Emotion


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
        self.pending: Cue | None = None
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

    def offer(self, cue: Cue | None) -> None:
        if not self.enabled or cue is None:
            return
        if self.active is not None:
            self.pending = cue
            return
        self.cancel = Event()
        cancel = self.cancel

        def play_call() -> tuple[str, int]:
            return cue.value, play(clip(cue), cancel, gain=.55)

        self.active = self.pool.submit(play_call)
        self.active.add_done_callback(self._completed.emit)

    @Slot(object)
    def finish(self, future: Future) -> None:
        if future is not self.active:
            return
        self.active = None
        try:
            self.playback.emit(*future.result())
        except Exception as exc:
            self.pending = None
            for control in self.buttons:
                control.setToolTip(f"Uscita audio non disponibile. {exc}")
            self.failure.emit(str(exc))
        cue, self.pending = self.pending, None
        self.offer(cue)

    def stop(self) -> None:
        self.pending = None
        self.cancel.set()

    def close(self) -> None:
        self.enabled = False
        self.stop()
        self.pool.shutdown(wait=True, cancel_futures=True)
