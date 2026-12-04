"""Vita is a separate Simula view over the shared autonomous world."""

from concurrent.futures import Future, ThreadPoolExecutor
from secrets import randbelow
from time import perf_counter

import numpy as np
from PySide6.QtCore import QSignalBlocker, Qt, Signal, Slot
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QListWidget, QMenu, QPushButton, QSpinBox, QVBoxLayout, QWidget

from desktop.route_editor import LifeViewport, RouteEditor
from desktop.sim_audio import REACTION_SOUND, SimulationAudio
from desktop.widgets import button, card, label
from simulation.duck_world import compatible_size, duck_color, duck_name
from simulation.expressions import MOODS, Emotion
from simulation.life import Action, Life
from simulation.life_traits import PRIORITY, PlayEventKind
from simulation.policies import CONTROL_HZ, PolicyBank
from simulation.route import Kind, Prop


STEP = 1 / CONTROL_HZ
VIEW_INTERVAL = 1 / 30
CROWD_VIEW_INTERVAL = 1 / 20
LARGE_SCENE_THRESHOLD = 8


class LifePanel(QWidget):
    assembled = Signal(object)

    def __init__(self, bank: PolicyBank, audio: SimulationAudio) -> None:
        super().__init__()
        self.bank = bank
        self.audio = audio
        self.life: Life | None = None
        self.running = False
        self.editing = False
        self.resume_after_edit = False
        self.last = perf_counter()
        self.accumulated = self.last_frame = self.last_status = 0.
        self.crowd_draw_time = 0.
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="microduck-scena")
        self.pending: Future | None = None
        self.assembled.connect(self.accept_world)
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
        self.focus.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.focus.setMinimumContentsLength(13)
        self.focus.currentIndexChanged.connect(self.center)
        controls.addWidget(self.focus)
        self.cursor = QPushButton("Segui cursore")
        self.cursor.setCheckable(True)
        self.cursor.toggled.connect(self.refresh_tracking)
        controls.addWidget(self.cursor)
        controls.addWidget(audio.button())
        stage_layout.addLayout(controls)
        self.viewport = LifeViewport()
        self.viewport.setMinimumHeight(205)
        stage_layout.addWidget(self.viewport, 1)
        self.message = label("", "metric")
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
        self.count = QSpinBox()
        self.count.setAccessibleName("Numero di paperotti")
        self.count.setRange(1, 2147483647)
        self.count.setValue(3)
        self.count.setMinimumWidth(75)
        self.count.setKeyboardTracking(False)
        row.addWidget(self.count)
        self.apply_count = button("Applica", self.change_count)
        row.addWidget(self.apply_count)
        controls_layout.addLayout(row)
        actions = QHBoxLayout()
        self.play = button("Avvia", self.toggle, primary=True)
        actions.addWidget(self.play)
        self.new_scene = button("Nuova scena", self.restart)
        actions.addWidget(self.new_scene)
        controls_layout.addLayout(actions)
        self.edit = QPushButton("Modifica percorso")
        self.edit.setCheckable(True)
        self.edit.toggled.connect(self.toggle_editor)
        self.moods = QPushButton("Umori")
        self.moods.setAccessibleName("Prova un umore sul paperotto inquadrato")
        self.moods.setToolTip("Scegli un umore per il paperotto inquadrato. Dalla vista di gruppo tocca al primo.")
        self.mood_menu = QMenu(self.moods)
        self.mood_actions = {}
        for mood in MOODS:
            action = self.mood_menu.addAction(mood.value)
            action.triggered.connect(lambda _checked=False, selected=mood: self.show_mood(selected))
            self.mood_actions[mood] = action
        self.moods.setMenu(self.mood_menu)
        row = QHBoxLayout()
        row.addWidget(self.edit, 1)
        row.addWidget(self.moods)
        controls_layout.addLayout(row)
        sidebar.addWidget(controls)

        self.actor_card, actors_layout = card("Nella scena")
        self.people = QListWidget()
        self.people.setAccessibleName("Stato dei paperotti")
        self.people.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.people.setTextElideMode(Qt.TextElideMode.ElideRight)
        actors_layout.addWidget(self.people)
        sidebar.addWidget(self.actor_card)

        self.event_card, event_layout = card("Ultimi incontri")
        self.events = label("In attesa di un incontro.", "muted")
        self.events.setWordWrap(True)
        self.events.setMinimumHeight(48)
        event_layout.addWidget(self.events)
        sidebar.addWidget(self.event_card)

        self.editor_card, editor_layout = card("Oggetti del percorso")
        self.editor = RouteEditor()
        self.viewport.drop.connect(self.editor.place)
        self.editor.requested.connect(self.change_layout)
        self.editor.problem.connect(self.notice)
        editor_layout.addWidget(self.editor)
        sidebar.addWidget(self.editor_card)
        self.editor_card.hide()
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
        self.count.interpretText()
        self.load(self.count.value(), self.editor.props)

    def change_layout(self, props: tuple[Prop, ...]) -> None:
        if self.life is not None:
            self.load(len(self.life.ducks), props)

    def load(self, count: int, props: tuple[Prop, ...]) -> None:
        if self.pending is not None:
            return
        try:
            compatible_size(count)
            if count <= LARGE_SCENE_THRESHOLD:
                self.install_world(Life(count, self.bank, props=props))
                return
            self.notice(f"Preparazione della scena con {count} paperotti…")
            self.apply_count.setEnabled(False)
            self.new_scene.setEnabled(False)
            self.editor.setEnabled(False)
            self.edit.setEnabled(False)
            self.pending = self.pool.submit(Life, count, self.bank, props=props)
            self.pending.add_done_callback(self.assembled.emit)
        except (RuntimeError, ValueError, OSError, MemoryError) as exc:
            self.notice(str(exc))

    @Slot(object)
    def accept_world(self, future: Future) -> None:
        if future is not self.pending:
            return
        self.pending = None
        self.apply_count.setEnabled(True)
        self.new_scene.setEnabled(True)
        self.editor.setEnabled(True)
        self.edit.setEnabled(True)
        try:
            self.install_world(future.result())
        except (RuntimeError, ValueError, OSError, MemoryError) as exc:
            self.notice(str(exc))

    def install_world(self, life: Life) -> None:
        self.audio.stop()
        selection = self.focus.currentData()
        camera = self.viewport.camera
        saved = (camera.azimuth, camera.elevation, camera.distance, camera.lookat.copy(), self.viewport.follow)
        self.viewport.use_world(life.world, crowded=len(life.ducks) > LARGE_SCENE_THRESHOLD)
        self.life = life
        with QSignalBlocker(self.focus):
            self.focus.clear()
            self.focus.addItem("Tutti", None)
            for row in life.ducks:
                self.focus.addItem(f"{duck_name(row.number)} · {row.character.value}", row.number)
            self.focus.setCurrentIndex(max(0, self.focus.findData(selection)))
        self.people.clear()
        for duck in life.ducks:
            self.people.addItem(f"{duck_name(duck.number)} · {duck.character.value}\n{duck.action.value}")
            self.people.item(duck.number).setForeground(QColor(duck_color(duck.number)))
        visible_rows = min(3, self.people.count())
        rows_height = sum(self.people.sizeHintForRow(i) + 2 * self.people.spacing() for i in range(visible_rows))
        self.people.setFixedHeight(max(64, rows_height + 2 * self.people.frameWidth() + 4))
        self.editor.update_items(life.world.props)
        self.message.hide()
        self.start(running=not self.editing)
        if self.editing and saved[2] > 0:
            camera.azimuth, camera.elevation, camera.distance = saved[:3]
            camera.lookat[:] = saved[3]
            self.viewport.follow = saved[4]
            self.present(perf_counter(), force=True)

    def start(self, *, running: bool) -> None:
        self.running = running
        self.last = perf_counter()
        self.accumulated = 0.
        self.play.setEnabled(not self.editing)
        self.play.setText("Pausa" if running else "Avvia")
        self.center()
        self.refresh_status()

    def restart(self) -> None:
        if self.life is None or self.viewport.renderer is None or self.viewport.twin is not self.life.world:
            self.change_count()
            return
        try:
            self.audio.stop()
            self.life.reset(randbelow(1 << 32))
            self.viewport.remember_pose(self.life.world.data)
            self.message.hide()
            self.start(running=not self.editing)
        except (RuntimeError, ValueError, OSError, FloatingPointError) as exc:
            self.fail(exc)

    def toggle(self) -> None:
        if self.life is None:
            self.change_count()
            return
        self.running = not self.running
        if not self.running:
            self.audio.stop()
        self.last = perf_counter()
        self.accumulated = 0.
        self.play.setText("Pausa" if self.running else "Avvia")
        self.present(self.last, force=True)

    def toggle_editor(self, enabled: bool) -> None:
        self.editing = enabled
        self.viewport.placing = enabled
        self.editor_card.setVisible(enabled)
        self.actor_card.setVisible(not enabled)
        self.event_card.setVisible(not enabled)
        self.play.setEnabled(not enabled)
        self.edit.setText("Esci dalla modifica" if enabled else "Modifica percorso")
        if enabled:
            self.resume_after_edit = self.running
            self.running = False
            self.audio.stop()
            self.focus.setCurrentIndex(0)
            self.center()
        else:
            self.running = self.resume_after_edit
        self.play.setText("Pausa" if self.running else "Avvia")
        self.last = perf_counter()
        self.accumulated = 0.
        self.refresh_tracking()

    def center(self) -> None:
        if self.life is None:
            return
        selected = self.focus.currentData()
        count = len(self.life.ducks)
        single = not self.editing and (selected is not None or count == 1)
        if single:
            self.life.world.trunk = self.life.world.actors[selected or 0].trunk
        self.viewport.follow = single
        camera = self.viewport.camera
        camera.lookat[:] = (0, 0, .13)
        large = count > LARGE_SCENE_THRESHOLD
        camera.azimuth, camera.elevation = (139, -23) if single else (135, -52 if large else -40)
        bounds = self.life.world.bounds
        extent = float(np.linalg.norm(bounds)) * 1.96 if large else float(np.max(bounds)) * 1.77
        overview = max(1.64, extent)
        camera.distance = .65 if single else overview
        self.viewport.zoom_limit = max(7., overview * 2)
        self.refresh_tracking()
        self.present(perf_counter(), force=True)

    def refresh_tracking(self) -> None:
        allowed = (not self.editing and self.life is not None
                   and (len(self.life.ducks) == 1 or self.focus.currentData() is not None))
        self.cursor.setEnabled(allowed)
        self.cursor.setToolTip("Muovi il cursore dentro la vista."
                               if allowed else "Inquadra un paperotto per fargli seguire il cursore.")
        self.viewport.track_pointer(allowed and self.cursor.isChecked())
        self.moods.setEnabled(not self.editing and self.life is not None and self.pending is None)

    def show_mood(self, emotion: Emotion) -> None:
        if self.life is None or self.editing or self.pending is not None:
            return
        number = self.focus.currentData() or 0
        duck = self.life.ducks[number]
        if not duck.show_mood(emotion, "prova manuale"):
            self.notice(f"Aspetta che {duck_name(number)} sia in equilibrio e abbia finito il percorso o il gioco.")
            return
        if self.focus.currentData() is None:
            self.focus.setCurrentIndex(self.focus.findData(number))
        self.message.hide()
        if not self.running:
            self.start(running=True)
        self.audio.offer(REACTION_SOUND.get(emotion))
        self.refresh_status()

    def advance(self, clock: float) -> None:
        increment = clock - self.last
        self.last = clock
        if not self.running or self.life is None or self.pending is not None:
            return
        try:
            self.accumulated = min(.12, self.accumulated + increment)
            deadline = perf_counter() + .009
            while self.accumulated >= STEP:
                self.viewport.remember_pose(self.life.world.data)
                self.step()
                self.accumulated -= STEP
                if perf_counter() >= deadline:
                    break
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
        focus = self.focus.currentData()
        call = max(self.life.frame_calls, key=lambda event: (PRIORITY[event.call], event.actor == focus), default=None)
        self.audio.offer(call)

    def present(self, clock: float, *, force: bool = False) -> None:
        if self.life is None:
            return
        crowded = len(self.life.ducks) > LARGE_SCENE_THRESHOLD
        interval = max(CROWD_VIEW_INTERVAL, self.crowd_draw_time) if crowded else VIEW_INTERVAL
        elapsed = clock - self.last_frame
        if not force and elapsed < interval:
            return
        try:
            draw_started = perf_counter()
            world = self.life.world
            data = world.data
            if self.running and not crowded:
                data = self.viewport.between_steps(data, min(1., self.accumulated / STEP))
            self.viewport.render(data)
            # Leave time for the shared physics step between expensive crowd frames.
            if crowded:
                self.last_frame = perf_counter()
                self.crowd_draw_time = self.last_frame - draw_started
            else:
                self.last_frame = clock if force else self.last_frame + int(elapsed / interval) * interval
        except (RuntimeError, ValueError, OSError, FloatingPointError) as exc:
            self.fail(exc)

    def refresh_status(self) -> None:
        world_time = self.life.world.data.time
        self.time_label.setText(f"{world_time:.1f}".replace(".", ",") + " s simulati")
        for duck in self.life.ducks:
            emotion = duck.reactions.emotion
            name = duck_name(duck.number)
            action = duck.action.value
            if emotion != Emotion.CALM:
                action += f" · {emotion.value}"
            caption = f"{name} · {duck.character.value}\n{action}"
            item = self.people.item(duck.number)
            if item.text() != caption:
                item.setText(caption)
                item.setToolTip(caption)
        lines = [(event.tick, f"{duck_name(event.sender)} saluta {duck_name(event.receiver)}"
                  if event.action == Action.GREET else f"{duck_name(event.sender)} risponde a {duck_name(event.receiver)}")
                 for event in list(self.life.events)[-3:]]
        for event in list(self.life.object_events)[-3:]:
            verb = "spinge la palla" if event.kind is Kind.BALL else f"tocca {event.kind.value.lower()}"
            lines.append((event.tick, f"{duck_name(event.actor)} {verb}"))
        for event in list(self.life.play_events)[-3:]:
            name, peer = duck_name(event.owner), duck_name(event.peer)
            match event.kind:
                case PlayEventKind.INVITE:
                    summary = f"{name} invita {peer} a giocare"
                case PlayEventKind.CHASE:
                    summary = f"{name} rincorre {peer} per gioco"
                case PlayEventKind.PASS:
                    summary = f"{name} preferisce osservare"
            lines.append((event.tick, summary))
        caption = "\n".join(line for _, line in sorted(lines, reverse=True)[:3])
        if not caption:
            caption = ("Il paperotto esplora da solo." if len(self.life.ducks) == 1 else "In attesa di un incontro.")
        if self.events.text() != caption:
            self.events.setText(caption)

    def notice(self, value: str) -> None:
        self.message.setText(value)
        self.message.show()

    def fail(self, issue) -> None:
        self.running = False
        self.play.setText("Avvia")
        self.play.setEnabled(False)
        self.notice(str(issue))

    def close_resources(self) -> None:
        self.pool.shutdown(wait=True, cancel_futures=True)
        self.viewport.close_renderer()
