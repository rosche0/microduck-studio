"""Simula controls for expressive reactions to the measured simulation state."""

from math import cos, radians

import mujoco as mj
import numpy as np
from PySide6.QtWidgets import QHBoxLayout, QMenu, QPushButton, QWidget

from desktop.widgets import label
from simulation.expressions import GESTURES, Emotion, Expression, Reactions
from simulation.getup_trial import FALL_HEIGHT_M, FALL_TILT_DEG, ground_pose
from simulation.twin import Twin


GENTLE_PUSH_N = 1.15
GENTLE_PUSH_TICKS = 8
FALL_UPRIGHT = cos(radians(FALL_TILT_DEG))

INTERACTIONS = {
    "pet": (Emotion.HAPPY, "carezza"),
    "attention": (Emotion.CURIOUS, "richiamo"),
}


class EmotionControls(QWidget):
    def __init__(self, interact) -> None:
        super().__init__()
        self.reactions = Reactions()
        self.twin: Twin | None = None
        self.push_ticks = 0
        self.push_direction = np.zeros(3)
        self.wrench = np.zeros(6)
        self.view_key = None
        self.status = label("", "emotionStatus")
        self.menu_button = QPushButton("Emozioni")
        self.menu_button.setAccessibleName("Emozioni e interazioni con il paperotto")
        self.menu = QMenu(self.menu_button)
        self.pet = self.menu.addAction("Accarezza")
        self.attention = self.menu.addAction("Attira l’attenzione")
        self.push = self.menu.addAction("Dai una spintarella")
        self.pet.triggered.connect(lambda: interact("pet"))
        self.attention.triggered.connect(lambda: interact("attention"))
        self.push.triggered.connect(lambda: interact("push"))
        previews = self.menu.addMenu("Prova un’emozione")
        self.previews = {}
        for emotion in GESTURES:
            action = previews.addAction(emotion.value)
            action.triggered.connect(lambda _checked=False, selected=emotion: interact(selected))
            self.previews[emotion] = action
        self.menu_button.setMenu(self.menu)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.status)
        layout.addWidget(self.menu_button)
        self.refresh(protected=False)

    def use(self, twin: Twin) -> None:
        self.twin = twin
        model = twin.model
        feet = {mj.mj_name2id(model, mj.mjtObj.mjOBJ_GEOM, f"{side}_foot_collision")
                for side in ("left", "right")}
        self.ground_surfaces = set(np.flatnonzero(model.geom_bodyid == 0))
        self.body_geoms = set(twin.robot_geoms).difference(feet)
        self.reset()

    def reset(self) -> None:
        self.reactions.reset()
        self.push_ticks = 0
        self.push_direction[:] = 0

    def available(self, protected: bool) -> bool:
        twin = self.twin
        return (twin is not None and twin.torque and twin.mouth_slot is not None and not protected
                and twin.policy == twin.gait and not self.reactions.fallen)

    def steady(self) -> bool:
        twin = self.twin
        return bool(twin.data.xmat[twin.trunk, 8] >= 0.93)

    def still(self) -> bool:
        twin = self.twin
        return not np.any(abs(twin.twist) > 1e-6) and np.linalg.norm(twin.data.qvel[twin.root_v:twin.root_v+2]) < .08

    def animate(self, protected: bool) -> bool:
        return (self.available(protected) and self.steady() and not self.push_ticks
                and (self.reactions.emotion != Emotion.BORED or self.still()))

    def request(self, action: str | Emotion, *, direction: np.ndarray | None = None) -> None:
        if isinstance(action, Emotion):
            self.reactions.interact(action, "prova manuale")
        elif action == "push":
            if not self.push_ticks:
                matrix = self.twin.data.xmat[self.twin.trunk].reshape(3, 3)
                self.push_direction[:] = matrix[0, 1], matrix[1, 1], 0
                if direction is not None:
                    self.push_direction[:2] = direction[:2]
                length = np.linalg.norm(self.push_direction)
                self.push_direction[:] = self.push_direction / length if length > .01 else (0, 1, 0)
                self.push_ticks = GENTLE_PUSH_TICKS
        else:
            self.reactions.interact(*INTERACTIONS[action])

    def step(self, protected: bool, *, gaze: tuple[float, float] | None = None) -> None:
        if self.push_ticks and self.available(protected):
            self.push_ticks -= 1
            self.twin.nudge(tuple(GENTLE_PUSH_N * self.push_direction))
        else:
            self.push_ticks = 0
            expression = self.reactions.pose() if self.animate(protected) else None
            if expression is not None:
                # Limit neck mass transfer while the gait controller is walking.
                if not self.still():
                    _, pitch, yaw, roll = expression.head_rad
                    expression = Expression((0, .30 * pitch, .30 * yaw, .30 * roll),
                                            expression.beak_rad_from_closed, expression.beak_blend)
            if gaze is None and expression is None:
                self.twin.step()
            else:
                self.twin.step(expression=expression, gaze=gaze)

    def observe(self, protected: bool) -> None:
        twin = self.twin
        steady = self.steady()
        fallen = False
        if (twin.data.xmat[twin.trunk, 8] <= FALL_UPRIGHT
                and twin.data.xpos[twin.trunk, 2] <= FALL_HEIGHT_M):
            fallen = ground_pose(twin, self.ground_surfaces, self.body_geoms, self.wrench, 0.0, 0.0).fallen
        idle = self.available(protected) and steady and self.still()
        watch_only = twin.mouth_slot is None and not protected and steady
        self.reactions.observe(force_n=twin.last_nudge_n, fallen=fallen, steady=steady, idle=idle,
                               animate=self.animate(protected) or watch_only)
        self.refresh(protected)

    def refresh(self, protected: bool) -> None:
        emotion = self.reactions.emotion
        reason = self.reactions.reason
        active = self.available(protected)
        articulated = self.twin is not None and self.twin.mouth_slot is not None
        key = (emotion, reason, active, bool(self.push_ticks), protected, articulated)
        if key == self.view_key:
            return
        self.view_key = key
        title = f"{emotion.value} · {reason}" if reason else emotion.value
        if self.status.text() != title:
            self.status.setText(title)
            self.status.setAccessibleName(f"Emozione attuale, {title}")
        if self.status.property("emotion") != emotion.value:
            self.status.setProperty("emotion", emotion.value)
            self.status.style().unpolish(self.status)
            self.status.style().polish(self.status)
        self.status.setMinimumWidth(self.status.fontMetrics().horizontalAdvance(title) + 24)
        for action in (self.pet, self.attention, *self.previews.values()):
            action.setEnabled(active)
        self.push.setEnabled(active and not self.push_ticks)
        hint = "I gesti usano testa e becco quando il paperotto è fermo e in equilibrio."
        if not articulated:
            hint = "Seleziona la scena Becco per provare le interazioni con la mandibola."
        elif protected:
            hint = "La prova di movimento ha la precedenza sui gesti emotivi."
        self.status.setToolTip(hint)
        self.menu_button.setToolTip(hint)
