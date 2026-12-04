"""Vita is a separate Simula view over the shared autonomous world."""

from secrets import randbelow
from time import perf_counter

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from desktop.viewport import Viewport
from desktop.widgets import button, card, label
from simulation.duck_world import NAMES, SHELL_COLORS
from simulation.expressions import Emotion
from simulation.life import Action, Life
from simulation.policies import CONTROL_HZ, PolicyBank


STEP = 1 / CONTROL_HZ
VIEW_INTERVAL = 1 / 30


class LifePanel(QWidget):
    def __init__(self, bank: PolicyBank) -> None:
        super().__init__()
        self.bank = bank
        self.life: Life | None = None
        self.running = False
        self.last = perf_counter()
        self.accumulated = self.last_frame = self.last_status = 0.
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(13)

        stage, stage_layout = card("")
        controls = QHBoxLayout()
        self.time_label = label("0,0 s simulati", "muted")
        controls.addWidget(self.time_label, 1)
        controls.addWidget(label("Inquadra", "muted"))
        self.focus = QComboBox()
        self.focus.setAccessibleName("Paperotto inquadrato")
        self.focus.currentIndexChanged.connect(self.center)
        controls.addWidget(self.focus)
        self.cursor = QPushButton("Segui cursore")
        self.cursor.setCheckable(True)
        self.cursor.toggled.connect(self.refresh_tracking)
        controls.addWidget(self.cursor)
        stage_layout.addLayout(controls)
        self.viewport = Viewport(width=900, height=600)
        self.viewport.setMinimumHeight(205)
        stage_layout.addWidget(self.viewport, 1)
        self.message = label("", "error")
        self.message.setWordWrap(True)
        self.message.hide()
        stage_layout.addWidget(self.message)
        root.addWidget(stage, 1)

        panel = QWidget()
        panel.setFixedWidth(286)
        sidebar = QVBoxLayout(panel)
        sidebar.setContentsMargins(0, 0, 0, 0)
        controls, controls_layout = card("")
        row = QHBoxLayout()
        row.addWidget(label("Paperotti", "section"), 1)
        self.count = QComboBox()
        self.count.setAccessibleName("Numero di paperotti")
        for count in range(1, len(NAMES) + 1):
            self.count.addItem(str(count), count)
        self.count.setCurrentIndex(1)
        self.count.currentIndexChanged.connect(self.change_count)
        row.addWidget(self.count)
        controls_layout.addLayout(row)
        actions = QHBoxLayout()
        self.play = button("Avvia", self.toggle, primary=True)
        actions.addWidget(self.play)
        self.new_scene = button("Nuova scena", self.restart)
        actions.addWidget(self.new_scene)
        controls_layout.addLayout(actions)
        sidebar.addWidget(controls)

        actors, actors_layout = card("Nella scena")
        self.rows = []
        for name, color in zip(NAMES, SHELL_COLORS, strict=True):
            row = QWidget()
            row.setObjectName("transparent")
            fields = QHBoxLayout(row)
            fields.setContentsMargins(0, 3, 0, 3)
            identity = label(name, "section")
            identity.setStyleSheet(f"color: {color};")
            identity.setFixedWidth(40)
            action = label("", "muted")
            action.setWordWrap(True)
            fields.addWidget(identity)
            fields.addWidget(action, 1)
            actors_layout.addWidget(row)
            self.rows.append((row, action))
        sidebar.addWidget(actors)

        event_card, event_layout = card("Ultimi incontri")
        self.events = label("In attesa di un incontro.", "muted")
        self.events.setWordWrap(True)
        self.events.setMinimumHeight(48)
        event_layout.addWidget(self.events)
        sidebar.addWidget(event_card)
        sidebar.addStretch()
        root.addWidget(panel)

    def enter(self) -> None:
        self.last = perf_counter()
        self.accumulated = 0.
        if self.life is None:
            self.change_count()
        else:
            self.refresh_tracking()
            self.present(self.last, force=True)

    def change_count(self) -> None:
        try:
            life = Life(self.count.currentData(), self.bank)
            self.viewport.use(life.world)
        except (RuntimeError, ValueError, OSError) as exc:
            self.fail(exc)
            return
        self.life = life
        with QSignalBlocker(self.focus):
            self.focus.clear()
            self.focus.addItem("Tutti", None)
            for duck in life.ducks:
                self.focus.addItem(NAMES[duck.number], duck.number)
        self.start()

    def start(self) -> None:
        self.running = True
        self.last = perf_counter()
        self.accumulated = 0.
        self.message.hide()
        self.play.setEnabled(True)
        self.play.setText("Pausa")
        self.center()
        self.refresh_status()

    def restart(self) -> None:
        if self.life is None or self.viewport.renderer is None or self.viewport.twin is not self.life.world:
            self.change_count()
            return
        try:
            self.life.reset(randbelow(1 << 32))
            self.viewport.remember_pose(self.life.world.data)
            self.start()
        except (RuntimeError, ValueError, OSError, FloatingPointError) as exc:
            self.fail(exc)

    def toggle(self) -> None:
        if self.life is None:
            self.change_count()
            return
        self.running = not self.running
        self.last = perf_counter()
        self.accumulated = 0.
        self.play.setText("Pausa" if self.running else "Avvia")
        self.present(self.last, force=True)

    def center(self) -> None:
        if self.life is None:
            return
        selected = self.focus.currentData()
        count = len(self.life.ducks)
        single = selected is not None or count == 1
        if single:
            self.life.world.trunk = self.life.world.actors[selected or 0].trunk
        self.viewport.follow = single
        camera = self.viewport.camera
        camera.lookat[:] = (0, 0, .13)
        camera.azimuth, camera.elevation = (139, -23) if single else (135, -39)
        camera.distance = .65 if single else 1.64
        self.refresh_tracking()
        self.present(perf_counter(), force=True)

    def refresh_tracking(self) -> None:
        allowed = self.life is not None and (len(self.life.ducks) == 1 or self.focus.currentData() is not None)
        self.cursor.setEnabled(allowed)
        self.cursor.setToolTip("Muovi il cursore dentro la vista."
                               if allowed else "Inquadra un paperotto per fargli seguire il cursore.")
        self.viewport.track_pointer(allowed and self.cursor.isChecked())

    def advance(self, clock: float) -> None:
        increment = clock - self.last
        self.last = clock
        if not self.running or self.life is None:
            return
        try:
            self.accumulated = min(.12, self.accumulated + increment)
            while self.accumulated >= STEP:
                self.viewport.remember_pose(self.life.world.data)
                self.step()
                self.accumulated -= STEP
            if clock - self.last_status >= .10:
                self.last_status = clock
                self.refresh_status()
        except (RuntimeError, ValueError, OSError, FloatingPointError) as exc:
            self.fail(exc)

    def step(self) -> None:
        selected = None
        target = None
        if self.viewport.hasMouseTracking():
            selected = self.focus.currentData() or 0
            twin = self.life.ducks[selected].twin
            forward = twin.data.xmat[twin.trunk].reshape(3, 3)[:, 0]
            target = self.viewport.target_under_cursor(twin.eye_position(), forward)
        self.life.step(target, selected)

    def present(self, clock: float, *, force: bool = False) -> None:
        if self.life is None or (not force and clock - self.last_frame < VIEW_INTERVAL):
            return
        try:
            self.last_frame = clock
            world = self.life.world
            data = self.viewport.between_steps(world.data, self.accumulated / STEP) if self.running else world.data
            self.viewport.render(data)
        except (RuntimeError, ValueError, OSError, FloatingPointError) as exc:
            self.fail(exc)

    def refresh_status(self) -> None:
        world_time = self.life.world.data.time
        self.time_label.setText(f"{world_time:.1f}".replace(".", ",") + " s simulati")
        ducks = self.life.ducks
        for index, (row, label_widget) in enumerate(self.rows):
            row.setVisible(index < len(ducks))
            if index < len(ducks):
                duck = ducks[index]
                emotion = duck.reactions.emotion
                caption = duck.action.value
                if emotion != Emotion.CALM:
                    caption += f" · {emotion.value}"
                if caption != label_widget.text():
                    label_widget.setText(caption)
        lines = []
        for event in list(self.life.events)[-3:][::-1]:
            name, peer = NAMES[event.sender], NAMES[event.receiver]
            lines.append(f"{name} saluta {peer}" if event.action == Action.GREET else f"{name} risponde a {peer}")
        caption = "\n".join(lines) if lines else ("Il paperotto esplora da solo." if len(ducks) == 1
                                                  else "In attesa di un incontro.")
        if self.events.text() != caption:
            self.events.setText(caption)

    def fail(self, issue) -> None:
        self.running = False
        self.play.setText("Avvia")
        self.play.setEnabled(False)
        self.message.setText(str(issue))
        self.message.show()
