"""A close-up of the five actuated joints and their motion in the digital twin."""

from math import degrees, radians
from time import perf_counter

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QScrollArea, QSlider, QVBoxLayout, QWidget

from desktop.sim_audio import REACTION_SOUND, SimulationAudio
from desktop.viewport import Viewport
from desktop.widgets import button, card, label
from simulation.expressions import HEAD_JOINTS, MOODS, Emotion, Reactions
from simulation.policies import CONTROL_HZ, PolicyBank
from simulation.twin import Twin


STEP = 1 / CONTROL_HZ
JOINTS = (*HEAD_JOINTS, "mouth")
# The head inputs are offsets in degrees. The beak input is percent open.
PROBES = (
    ("Collo · avanti / indietro", -35, 25),
    ("Testa · alto / basso", -35, 35),
    ("Testa · destra / sinistra", -55, 55),
    ("Testa · inclinazione di lato", -15, 15),
    ("Becco · apertura / chiusura", 0, 100),
)
MOOD_DETAIL = {
    Emotion.HAPPY: "Testa indietro e aperture ritmate del becco, dalla risata di Pollen.",
    Emotion.SCARED: "Testa all’indietro e becco aperto di scatto. Gesto di Studio sui giunti documentati.",
    Emotion.CURIOUS: "Due inclinazioni di lato e brevi aperture del becco, dal gesto curioso di Pollen.",
    Emotion.TIRED: "Lo sbadiglio del firmware Pollen. Testa indietro e becco al 60% per un istante.",
}


class MotionPanel(QWidget):
    def __init__(self, bank: PolicyBank, audio: SimulationAudio) -> None:
        super().__init__()
        self.bank = bank
        self.audio = audio
        self.twin: Twin | None = None
        self.reactions = Reactions()
        self.manual = np.zeros(5)
        self.last = self.last_frame = self.accumulated = 0.

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(13)
        stage, stage_layout = card("")
        bar = QHBoxLayout()
        self.status = label(Emotion.CALM.value, "emotionStatus")
        bar.addWidget(self.status)
        bar.addStretch()
        bar.addWidget(self.audio.button())
        bar.addWidget(button("Centra testa", self.center))
        stage_layout.addLayout(bar)
        self.viewport = Viewport(width=900, height=600)
        self.viewport.setMinimumHeight(285)
        stage_layout.addWidget(self.viewport, 1)
        self.error = label("", "error")
        self.error.setWordWrap(True)
        self.error.hide()
        stage_layout.addWidget(self.error)
        root.addWidget(stage, 1)

        self.scroll = QScrollArea()
        self.scroll.setFixedWidth(394)
        self.scroll.setWidgetResizable(True)
        sidebar = QWidget()
        controls = QVBoxLayout(sidebar)
        controls.setContentsMargins(0, 0, 4, 0)
        controls.setSpacing(10)
        moods, mood_controls = card("Prova un umore")
        row = QHBoxLayout()
        self.mood_buttons = {}
        for mood in MOODS:
            control = button(mood.value, lambda _checked=False, selected=mood: self.show_mood(selected))
            row.addWidget(control, 1)
            self.mood_buttons[mood] = control
        mood_controls.addLayout(row)
        self.description = label("Scegli un umore e osserva testa e becco.", "muted")
        self.description.setWordWrap(True)
        self.description.setMinimumHeight(34)
        mood_controls.addWidget(self.description)
        controls.addWidget(moods)

        axes, axis_controls = card("Movimenti documentati")
        table = QGridLayout()
        table.setHorizontalSpacing(9)
        table.setVerticalSpacing(5)
        table.setColumnStretch(0, 1)
        right = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        table.addWidget(label("Movimento", "muted"), 0, 0)
        table.addWidget(label("Corsa", "muted"), 0, 1, right)
        table.addWidget(label("In diretta", "muted"), 0, 2, right)
        self.limits = []
        self.readings = []
        self.axis = QComboBox()
        self.axis.setAccessibleName("Movimento da provare")
        for row, (name, _, _) in enumerate(PROBES, start=1):
            self.axis.addItem(name)
            limit, reading = label("—"), label("—", "metric")
            self.limits.append(limit)
            self.readings.append(reading)
            table.addWidget(label(name), row, 0)
            table.addWidget(limit, row, 1, right)
            table.addWidget(reading, row, 2, right)
        axis_controls.addLayout(table)
        guide = label("Corsa documentata da Pollen. Angoli dal gemello.", "muted")
        guide.setWordWrap(True)
        axis_controls.addWidget(guide)
        axis_controls.addWidget(self.axis)
        manual = QHBoxLayout()
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setAccessibleName("Posa del movimento selezionato")
        self.slider.setToolTip("Il cursore usa una corsa ridotta per collo e testa.")
        self.requested = label("0°", "metric")
        self.requested.setMinimumWidth(38)
        manual.addWidget(self.slider, 1)
        manual.addWidget(self.requested)
        manual.addWidget(button("Neutro", self.neutral))
        axis_controls.addLayout(manual)
        controls.addWidget(axes)
        controls.addStretch()
        self.scroll.setWidget(sidebar)
        root.addWidget(self.scroll)
        self.axis.currentIndexChanged.connect(self.select_axis)
        self.slider.valueChanged.connect(self.request)
        self.select_axis(0)

    def enter(self) -> None:
        self.last, self.last_frame, self.accumulated = perf_counter(), 0., 0.
        self.error.hide()
        try:
            if self.twin is None:
                self.twin = Twin("becco", bank=self.bank)
                self.twin.command_mouth(0.)
                for _ in range(CONTROL_HZ):
                    self.twin.step()
                for name, value in zip(JOINTS, self.limits, strict=True):
                    low, high = map(degrees, self.twin.model.joint(name).range)
                    value.setText(f"{low:.0f}° … {high:+.0f}°".replace("-", "−"))
            if self.viewport.renderer is None:
                self.viewport.use(self.twin)
                self.center()
            self.refresh()
        except (RuntimeError, ValueError, OSError, FloatingPointError) as exc:
            self.fail(exc)

    def center(self) -> None:
        if self.viewport.renderer is None:
            return
        self.viewport.follow = False
        self.viewport.camera.lookat[:] = self.twin.eye_position() + [-.025, 0., -.052]
        self.viewport.camera.azimuth, self.viewport.camera.elevation = 145, -8
        self.viewport.camera.distance = .43
        self.viewport.render(self.twin.data)

    def select_axis(self, index: int) -> None:
        _, low, high = PROBES[index]
        self.slider.setRange(low, high)
        self.neutral()

    def neutral(self) -> None:
        self.slider.setValue(0)
        self.request(0)
        self.description.setText("Scegli un umore e osserva testa e becco.")
        self.refresh()

    def request(self, value: int) -> None:
        unit = "%" if JOINTS[self.axis.currentIndex()] == "mouth" else "°"
        self.requested.setText(f"{value}{unit}")
        self.reactions.reset()

    def show_mood(self, mood: Emotion) -> None:
        self.slider.setValue(0)
        self.reactions.interact(mood, "prova manuale")
        self.description.setText(MOOD_DETAIL[mood])
        self.audio.offer(REACTION_SOUND.get(mood))
        self.refresh()

    def step(self) -> None:
        axis, value = self.axis.currentIndex(), self.slider.value()
        target = np.zeros_like(self.manual)
        target[axis] = value / 100 if JOINTS[axis] == "mouth" else radians(value)
        self.manual += np.clip(target - self.manual, -2 * STEP, 2 * STEP)
        self.twin.command(head=self.manual[:4])
        self.twin.command_mouth(float(self.manual[-1]))
        upright = self.twin.data.xmat[self.twin.trunk, 8]
        ready = bool(upright > .93 and not np.any(abs(self.manual) > 1e-6))
        self.twin.step(expression=self.reactions.pose() if ready else None)
        self.reactions.observe(force_n=0., fallen=False, steady=ready, idle=False, animate=ready)

    def advance(self, clock: float) -> None:
        if self.viewport.renderer is None or self.error.isVisible():
            return
        self.accumulated = min(.10, self.accumulated + clock - self.last)
        self.last = clock
        try:
            while self.accumulated >= STEP:
                self.step()
                self.accumulated -= STEP
        except (RuntimeError, ValueError, OSError, FloatingPointError) as exc:
            self.fail(exc)

    def present(self, clock: float) -> None:
        if self.viewport.renderer is None or self.error.isVisible() or clock - self.last_frame < 1 / 30:
            return
        try:
            self.viewport.render(self.twin.data)
            self.refresh()
            self.last_frame = clock
        except (RuntimeError, ValueError, OSError, FloatingPointError) as exc:
            self.fail(exc)

    def refresh(self) -> None:
        mood = self.reactions.emotion.value
        if mood != self.status.property("emotion"):
            self.status.setText(mood)
            self.status.setAccessibleName(f"Umore attuale, {mood}")
            self.status.setProperty("emotion", mood)
            self.status.style().unpolish(self.status)
            self.status.style().polish(self.status)
        if self.twin is not None:
            for name, value in zip(JOINTS, self.readings, strict=True):
                angle = degrees(self.twin.data.joint(name).qpos[0])
                value.setText(f"{angle:+.1f}°".replace(".", ",").replace("-", "−"))

    def fail(self, issue: Exception) -> None:
        self.error.setText(f"Vista dei movimenti non disponibile. {issue}")
        self.error.show()

    def leave(self) -> None:
        self.neutral()
        self.viewport.close_renderer()
