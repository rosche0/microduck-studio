"""Launch the Microduck Studio desktop."""

import csv
import logging
from math import ceil, degrees, isfinite, radians
from pathlib import Path
from secrets import randbelow
from time import perf_counter

import mujoco as mj
from PySide6.QtCore import QSignalBlocker, Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFormLayout, QHBoxLayout,
    QMainWindow, QPushButton, QScrollArea, QSlider, QSpinBox, QStackedWidget, QVBoxLayout, QWidget,
)

from ai.assistant import AssistDrive
from desktop.assistant_panel import AssistantPanel
from desktop.drive import DriveControls
from desktop.emotions import EmotionControls
from desktop.guide import Guide
from desktop.life import LifePanel
from desktop.motions import MotionPanel
from desktop.pages import References, Sensors, Training
from desktop.project import Project
from desktop.project_stats import collect
from desktop.results import Results
from desktop.sim_audio import REACTION_SOUND, SimulationAudio
from desktop.viewport import Viewport
from desktop.widgets import Plot, button, card, decimal, label
from desktop.workspace import Diagnostics, Electronics, Environment, Manufacturing, Overview, PartsPanel, RuntimePanel
from models.paths import PROFILE
from simulation.course_layout import COURSE_SCENE, FINISH_M, OBSTACLES
from simulation.course_trial import CourseTrial
from simulation.expressions import Emotion
from simulation.gaze import Gaze
from simulation.getup_trial import FORCE_N as GETUP_FORCE_N, PULSE_S as GETUP_PULSE_S, GetUpTrial
from simulation.lift_layout import LIFT_SCENE
from simulation.lift_trial import LiftTrial
from simulation.policies import CONTROL_HZ, PolicyBank
from simulation.push_trial import FORCE_N, PULSE_S, TARGET_MPS, PushTrial
from simulation.terrain_layout import LABELS as TERRAIN_START_LABELS, TERRAIN_PREFIX, TERRAIN_SCENE
from simulation.twin import FLAT_TRIAL_SCENES, HOME_250_SCENES, SCENE_FILES, SHELL_COLORS, Twin


PAGES = {
    "Panoramica": (6, "Stato della sessione e misure del gemello"),
    "Gemello digitale": (0, "MuJoCo · asset Pollen Robotics · controllo ONNX"),
    "Controllo": (0, "Velocità, posa della testa, becco e comportamenti"),
    "Ambiente": (7, "Tensione BAM, attrito, ritardo e gioco meccanico"),
    "Meccanica": (0, "Ispezione cinematica e componenti del modello pubblico"),
    "Sensori": (1, "Fotocamera, matrice di profondità e IMU alimentate da MuJoCo"),
    "Telemetria": (2, "Campioni del loop di controllo a 50 Hz"),
    "Assistente": (5, "Comandi vocali, versi Pollen e visione con modelli locali"),
    "Addestramento": (3, "Sessioni CUDA con Pollen o Isaac Lab"),
    "Elettronica": (4, "Distinta di riferimento e revisione della scheda HAT pubblica"),
    "Diagnostica": (8, "Verifiche geometriche e dinamiche con report riproducibili"),
    "Produzione": (9, "Assiemi FreeCAD e parti di riferimento"),
    "Componenti": (10, "Distinta, prezzi retail e fonti di approvvigionamento"),
    "Runtime": (11, "Collaudo dei demoni Pollen in simulazione WSL2"),
    "Risultati": (12, "Confronta le reti sulla stessa prova di marcia"),
    "Guida": (13, "Primi passi, dati salvati e risoluzione dei problemi"),
    "Statistiche": (14, "Misure, collaudi, addestramento e rapporto esportabile"),
    "Vita": (15, "Lascia che i paperotti esplorino e interagiscano da soli"),
    "Movimenti reali": (16, "Collo, testa e becco del Microduck · movimenti documentati in prova sul gemello"),
}
NAVIGATION = {
    "Inizio": ("Panoramica",),
    "Simula": ("Gemello digitale", "Vita", "Movimenti reali", "Ambiente", "Meccanica", "Sensori", "Telemetria"),
    "Addestra": ("Addestramento",),
    "Risultati": ("Risultati",),
    "Progetto": ("Statistiche", "Assistente", "Componenti", "Elettronica", "Produzione", "Diagnostica", "Runtime"),
    "Guida": ("Guida",),
}
PAGE_GROUP = {page: group for group, pages in NAVIGATION.items() for page in pages}
SCENE_LABELS = {
    "piano": "Piano · backlash", "appartamento": "Appartamento · backlash",
    "palla": "Palla · backlash", "roller": "Roller", "contatti": "Tutti i contatti",
    "becco": "Becco ricostruito · 15 attuatori",
    COURSE_SCENE: "Percorso a ostacoli",
    LIFT_SCENE: "Banco di presa",
    TERRAIN_SCENE: "Terreno · scale, rampe e ghiaccio",
}
SKILLS = {
    "alpha_sitstand": "Siediti / Alzati", "alpha_ground_pick": "Presa a terra",
    "roulade": "Rotolata", "ball_kick_left": "Calcio SX", "ball_kick_right": "Calcio DX",
    "roller_crouch": "Accovacciati",
}
STEP_SECONDS = 1.0 / CONTROL_HZ


def viewport_interval_ms(refresh_hz: float) -> int:
    refresh_hz = refresh_hz if isfinite(refresh_hz) and refresh_hz > 0 else 60.0
    divisor = max(1, ceil(refresh_hz / 75))
    return round(1000 * divisor / refresh_hz)


class Studio(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Microduck Studio")
        self.resize(1340, 850)
        self.setMinimumSize(1010, 670)
        self.setStyleSheet(Path(__file__).with_name("style.qss").read_text(encoding="utf-8"))
        self.reference_bank = PolicyBank()
        self.bank = self.reference_bank
        self.running = False
        self.page = "Panoramica"
        self.recording = None
        self.writer = None
        self.prev_view_status = 0.0
        self.prev_sensors = 0.0
        self.prev_overview = 0.0
        self.accumulated = 0.0
        self.last = perf_counter()
        self.motion_trial: PushTrial | GetUpTrial | CourseTrial | LiftTrial | None = None
        self.gaze = Gaze()
        self.sim_audio = SimulationAudio()
        self.audio_reaction = None
        self.viewport = Viewport()
        self.viewport.setMinimumHeight(205)
        self.setCentralWidget(self.layout_shell())
        self.guide_shortcut = QShortcut(QKeySequence.StandardKey.HelpContents, self)
        self.guide_shortcut.activated.connect(lambda: self.navigate("Guida"))
        self.environment_parameters = self.environment.values()
        self.load_scene(self.scene_box.currentData())
        self.navigate(self.page)
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(12)
        self.timer.timeout.connect(self.update_loop)
        self.timer.start()
        self.frame_timer = QTimer(self)
        self.frame_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.frame_timer.setInterval(viewport_interval_ms(self.screen().refreshRate()))
        self.frame_timer.timeout.connect(self.update_viewport)
        self.frame_timer.start()

    def layout_shell(self) -> QWidget:
        shell = QWidget()
        frame = QVBoxLayout(shell)
        frame.setContentsMargins(0, 0, 0, 0)
        frame.setSpacing(0)
        bar = QWidget()
        bar.setObjectName("masthead")
        tabs = QHBoxLayout(bar)
        tabs.setContentsMargins(25, 12, 24, 12)
        tabs.setSpacing(6)
        tabs.addWidget(label("Microduck Studio", "brand"))
        tabs.addStretch(1)
        self.group_buttons = {}
        self.page_buttons = {}
        for group, pages in NAVIGATION.items():
            tab = button(group, lambda _checked=False, target=pages[0]: self.navigate(target))
            tab.setObjectName("mainTab")
            tab.setCheckable(True)
            self.group_buttons[group] = tab
            tabs.addWidget(tab)
        tabs.addStretch(1)
        self.status = label("Pausa", "status")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tabs.addWidget(self.status)
        frame.addWidget(bar)

        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(25, 22, 23, 18)
        body_layout.setSpacing(16)
        heading = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(4)
        self.title = label("", "pageTitle")
        self.subtitle = label("", "muted")
        titles.addWidget(self.title)
        titles.addWidget(self.subtitle)
        heading.addLayout(titles, 1)
        body_layout.addLayout(heading)
        self.section_bar = QWidget()
        entries = QHBoxLayout(self.section_bar)
        entries.setContentsMargins(0, 0, 0, 0)
        entries.setSpacing(6)
        for group, pages in NAVIGATION.items():
            if len(pages) <= 1:
                continue
            for page in pages:
                tab = button(page, lambda _checked=False, target=page: self.navigate(target))
                tab.setObjectName("subTab")
                tab.setCheckable(True)
                self.page_buttons[page] = tab
                entries.addWidget(tab)
        entries.addStretch(1)
        body_layout.addWidget(self.section_bar)
        self.message = label("", "error")
        self.message.setWordWrap(True)
        self.message.setVisible(False)
        body_layout.addWidget(self.message)
        self.stack = QStackedWidget()
        body_layout.addWidget(self.stack, 1)
        frame.addWidget(body, 1)
        self.stack.addWidget(self.simulation_page())
        self.sensors = Sensors()
        self.stack.addWidget(self.sensors)
        self.stack.addWidget(self.telemetry_page())
        self.training = Training(self.use_training_policy, self.show_training_results)
        self.stack.addWidget(self.training)
        self.references = References()
        self.electronics = Electronics(self.references)
        self.stack.addWidget(self.electronics)
        self.assistant = AssistantPanel(capture=self.assistant_frame, seated=lambda: self.twin.sitting,
                                        drive=self.assistant_request, stop=self.zero_inputs, parent=self)
        self.stack.addWidget(self.assistant)
        self.overview = Overview(self.navigate)
        self.stack.addWidget(self.overview)
        self.environment = Environment(self.apply_environment)
        self.stack.addWidget(self.environment)
        self.diagnostics = Diagnostics()
        self.stack.addWidget(self.diagnostics)
        self.manufacturing = Manufacturing()
        self.stack.addWidget(self.manufacturing)
        self.parts = PartsPanel()
        self.stack.addWidget(self.parts)
        self.runtime_panel = RuntimePanel()
        self.stack.addWidget(self.runtime_panel)
        self.results = Results(self.training.open_comparison, lambda: self.navigate("Addestramento"),
                               self.use_training_policy)
        self.stack.addWidget(self.results)
        self.guide = Guide(self.navigate, self.show_message)
        self.stack.addWidget(self.guide)
        self.project = Project(self.project_snapshot)
        self.stack.addWidget(self.project)
        self.life_panel = LifePanel(self.reference_bank, self.sim_audio)
        self.stack.addWidget(self.life_panel)
        self.motion_panel = MotionPanel(self.reference_bank, self.sim_audio)
        self.stack.addWidget(self.motion_panel)
        return shell

    def project_snapshot(self):
        return collect(self.twin, self.home_measures, scene=SCENE_LABELS[self.twin.scene_name],
                       renderer=self.viewport.renderer_name, emotion=self.emotions.status.text(),
                       image=self.viewport.render_image(self.twin.data))

    def simulation_page(self) -> QWidget:
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(13)
        stage, stage_layout = card("")
        top = QHBoxLayout()
        top.addWidget(label("Vista 3D", "section"), 1)
        self.emotions = EmotionControls(self.interact_with_duck)
        self.emotions.setObjectName("transparent")
        top.addWidget(self.emotions)
        self.center_button = button("Centra camera", self.recenter_camera)
        top.addWidget(self.center_button)
        stage_layout.addLayout(top)
        self.trial_buttons = QWidget()
        self.trial_buttons.setObjectName("transparent")
        tests = QHBoxLayout(self.trial_buttons)
        tests.setContentsMargins(0, 0, 0, 0)
        self.push_button = button("Prova spinta laterale", lambda: self.start_trial(PushTrial))
        self.push_button.setToolTip("Da HOME il gemello cammina e riceve una spinta. Disponibile in Piano e Becco.")
        tests.addWidget(self.push_button)
        self.getup_button = button("Prova rialzata", lambda: self.start_trial(GetUpTrial))
        self.getup_button.setToolTip("Il gemello cade durante la marcia e prova a rialzarsi. Disponibile in Piano e Becco.")
        tests.addWidget(self.getup_button)
        self.course_button = button("Percorso a ostacoli", self.start_course)
        self.course_button.setToolTip("Attraversa tre soglie con spinte di lato e recupero dopo la caduta.")
        tests.addWidget(self.course_button)
        self.lift_button = button("Presa e sollevamento", self.start_lift)
        self.lift_button.setToolTip("Stringe l’oggetto sul banco e misura sollevamento e tenuta del becco.")
        tests.addWidget(self.lift_button)
        tests.addStretch(1)
        stage_layout.addWidget(self.trial_buttons)
        stage_layout.addWidget(self.viewport, 1)
        pointer = QHBoxLayout()
        self.drive = DriveControls(self.viewport, self.apply_direct_drive)
        self.drive.mode.currentIndexChanged.connect(self.refresh_drive)
        self.mouse_game = QPushButton("Gioca col mouse")
        self.mouse_game.setCheckable(True)
        self.mouse_game.toggled.connect(self.refresh_mouse_play)
        self.mouse_game.setToolTip("Disponibile in Simula con il becco articolato e la coppia attiva.")
        pointer.addWidget(self.mouse_game)
        self.gaze_button = QPushButton("Segui cursore")
        self.gaze_button.setCheckable(True)
        self.gaze_button.setToolTip("Muovi il cursore dentro la vista. Il paperotto lo segue con la testa.")
        self.gaze_button.toggled.connect(self.toggle_cursor_gaze)
        pointer.addWidget(self.gaze_button)
        self.sim_audio_button = self.sim_audio.button()
        pointer.addWidget(self.sim_audio_button)
        self.viewport_hint = label("", "muted")
        self.viewport_hint.setWordWrap(True)
        pointer.addWidget(self.viewport_hint, 1)
        pointer.addWidget(self.drive.mode)
        stage_layout.addLayout(pointer)
        stage_layout.addWidget(self.drive.hint)
        self.live = label("", "metric")
        stage_layout.addWidget(self.live)
        self.trial_status = label("", "metric")
        self.trial_status.setWordWrap(True)
        self.trial_status.hide()
        stage_layout.addWidget(self.trial_status)
        layout.addWidget(stage, 1)
        self.inspector = QStackedWidget()
        self.inspector.setFixedWidth(312)
        self.inspector.addWidget(self.control_panel())
        self.inspector.addWidget(self.mechanics_panel())
        layout.addWidget(self.inspector)
        return widget

    def control_panel(self) -> QWidget:
        shell = QScrollArea()
        shell.setWidgetResizable(True)
        controls = QWidget()
        outer = QVBoxLayout(controls)
        outer.setContentsMargins(0, 0, 3, 0)
        world, world_layout = card("Ambiente")
        self.scene_box = QComboBox()
        for key in SCENE_FILES:
            self.scene_box.addItem(SCENE_LABELS[key], key)
        self.scene_box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.scene_box.setMinimumContentsLength(14)
        self.scene_box.setCurrentIndex(self.scene_box.findData("becco"))
        self.scene_box.currentIndexChanged.connect(lambda _: self.change_scene())
        world_layout.addWidget(self.scene_box)
        execution = QHBoxLayout()
        self.play_button = button("Avvia", self.toggle_run, primary=True)
        self.step_button = button("Passo", self.step_once)
        reset = button("Ripristina", self.reset)
        execution.addWidget(self.play_button)
        execution.addWidget(self.step_button)
        execution.addWidget(reset)
        world_layout.addLayout(execution)
        world_layout.addWidget(self.drive.pad_choice)
        outer.addWidget(world)

        self.terrain_controls, terrain_layout = card("Terreno")
        self.terrain_start = QComboBox()
        self.terrain_start.setAccessibleName("Punto di partenza sul terreno")
        self.terrain_start.setToolTip("Ripristina il paperotto nel punto scelto.")
        for name, title in TERRAIN_START_LABELS.items():
            self.terrain_start.addItem(title, name)
        terrain_form = QFormLayout()
        terrain_form.addRow("Partenza", self.terrain_start)
        terrain_layout.addLayout(terrain_form)
        self.terrain_start.currentIndexChanged.connect(self.change_terrain_start)
        self.terrain_overview = QPushButton("Vista d’insieme")
        self.terrain_overview.setCheckable(True)
        self.terrain_overview.toggled.connect(self.set_terrain_camera)
        terrain_layout.addWidget(self.terrain_overview)
        terrain_hint = label("Scale arancio, rampe verdi, pavimento scivoloso azzurro.", "muted")
        terrain_hint.setWordWrap(True)
        terrain_layout.addWidget(terrain_hint)
        outer.addWidget(self.terrain_controls)

        self.course_controls, course_layout = card("Percorso a ostacoli")
        seed_form = QFormLayout()
        self.course_seed = QSpinBox()
        self.course_seed.setRange(0, 2_147_483_647)
        self.course_seed.setAccessibleName("Seme delle spinte")
        self.course_seed.setToolTip("Ripeti la prova con lo stesso numero per riusare la sequenza di spinte.")
        self.course_seed.setValue(randbelow(self.course_seed.maximum() + 1))
        seed_form.addRow("Seme delle spinte", self.course_seed)
        course_layout.addLayout(seed_form)
        seed_actions = QHBoxLayout()
        self.course_randomize = button("Nuovo seme", self.randomize_course)
        seed_actions.addWidget(self.course_randomize)
        self.course_overview = button("Vista completa", self.set_course_camera)
        self.course_overview.setCheckable(True)
        seed_actions.addWidget(self.course_overview)
        course_layout.addLayout(seed_actions)
        outer.addWidget(self.course_controls)

        drive, drive_layout = card("Comandi di movimento")
        self.drive_form = form = QFormLayout()
        self.axes = [decimal(-0.3, 0.3, 0.05, " m/s"), decimal(-0.3, 0.3, 0.05, " m/s"),
                     decimal(-1.5, 1.5, 0.1, " rad/s")]
        for name, value in zip(("Avanti", "Laterale", "Imbardata"), self.axes):
            form.addRow(name, value)
            value.valueChanged.connect(self.update_command)
        self.head_yaw = decimal(-80, 80, 5, "°", 0)
        self.head_yaw.valueChanged.connect(self.update_command)
        form.addRow("Rotazione testa", self.head_yaw)
        self.beak = decimal(0, 100, 5, " %", 0)
        self.beak.valueChanged.connect(self.update_mouth)
        self.beak.setToolTip("Controllo manuale. Durante Presa a terra, Studio coordina il servo con il movimento del corpo.")
        form.addRow("Apertura becco", self.beak)
        drive_layout.addLayout(form)
        self.walk_button = button("Cammina", self.walk)
        self.halt_button = button("Fermo", lambda: self.assistant.halt())
        drive_row = QHBoxLayout()
        drive_row.addWidget(self.walk_button)
        drive_row.addWidget(self.halt_button)
        drive_layout.addLayout(drive_row)
        outer.addWidget(drive)

        skills, skills_layout = card("Comportamenti ufficiali")
        self.skill_selector = QComboBox()
        self.skill_selector.setToolTip("I comportamenti iniziano con la simulazione in marcia.")
        skills_layout.addWidget(self.skill_selector)
        self.skill_button = button("Esegui comportamento", self.run_skill)
        skills_layout.addWidget(self.skill_button)
        outer.addWidget(skills)

        safety, safety_layout = card("")
        stop = button("Disinserisci coppia simulata", self.cut_torque)
        stop.setObjectName("cut")
        safety_layout.addWidget(stop)
        outer.addWidget(safety)
        outer.addStretch()
        shell.setWidget(controls)
        return shell

    def mechanics_panel(self) -> QWidget:
        scroller = QScrollArea()
        scroller.setWidgetResizable(True)
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 3, 0)
        frame, section = card("Ispezione del modello")
        self.mechanical_stats = label("", "muted")
        self.mechanical_stats.setWordWrap(True)
        section.addWidget(self.mechanical_stats)
        shell = QCheckBox("Nascondi scocca")
        shell.toggled.connect(lambda checked: setattr(self.viewport, "open_shell", checked))
        section.addWidget(shell)
        section.addWidget(label("Separazione delle parti"))
        explosion = QSlider(Qt.Orientation.Horizontal)
        explosion.setRange(0, 150)
        explosion.valueChanged.connect(lambda value: setattr(self.viewport, "explosion", value / 100))
        section.addWidget(explosion)
        self.color = QComboBox()
        self.color.addItems(["Materiali MJCF", *SHELL_COLORS])
        self.color.currentTextChanged.connect(self.apply_color)
        section.addWidget(self.color)
        layout.addWidget(frame)
        joints, joints_layout = card("Articolazioni · posa di ispezione")
        self.joint_form = QFormLayout()
        joints_layout.addLayout(self.joint_form)
        joints_layout.addWidget(button("Ripristina posa di ispezione", self.new_preview))
        layout.addWidget(joints)
        scroller.setWidget(body)
        return scroller

    def telemetry_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        self.plots = [Plot("Altezza del tronco", "m", "#8ce2d0", (0.0, 0.2)),
                      Plot("Velocità longitudinale", "m/s", "#8cb9f2", (-0.3, 0.3)),
                      Plot("Coppia massima istantanea", "N·m", "#f0bf81", (0.0, 1.0))]
        self.record_toggle = button("Registra CSV", self.toggle_record, primary=True)
        self.record_status = label("Campionamento alla frequenza del controller", "muted")
        row = QHBoxLayout()
        row.addWidget(self.record_toggle)
        row.addWidget(self.record_status, 1)
        layout.addLayout(row)
        for plot in self.plots:
            layout.addWidget(plot, 1)
        return page

    def show_message(self, issue=None) -> None:
        self.message.setText(str(issue) if issue else "")
        self.message.setVisible(issue is not None)
        if issue is not None:
            logging.warning("%s: %s", self.page, issue)

    def show_training_results(self, path: Path | None = None) -> None:
        self.navigate("Risultati")
        if path is not None:
            self.results.select_report(path)

    def handle_activation(self, request: dict) -> None:
        if self.isMinimized():
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.raise_()
        self.activateWindow()
        report = request.get("report")
        page = request.get("page")
        if isinstance(report, str) and report:
            self.navigate("Risultati")
            if self.results.select_report(Path(report)):
                self.results.play_selected()
        elif isinstance(page, str) and page in PAGES:
            self.navigate(page)

    def navigate(self, page: str) -> None:
        if self.page != page:
            self.sim_audio.stop()
            if self.page == "Movimenti reali":
                self.motion_panel.leave()
        if page not in {"Gemello digitale", "Controllo"}:
            self.drive.release()
        self.page = page
        index, caption = PAGES[page]
        self.title.setText(page)
        self.subtitle.setText(caption)
        self.stack.setCurrentIndex(index)
        selected = "Gemello digitale" if page == "Controllo" else page
        group = PAGE_GROUP[selected]
        self.status.setVisible(group == "Simula" and page not in {"Vita", "Movimenti reali"})
        show_trial = page in {"Gemello digitale", "Controllo"}
        self.emotions.setVisible(show_trial)
        self.trial_buttons.setVisible(show_trial)
        self.trial_status.setVisible(show_trial and bool(self.trial_status.text()))
        self.section_bar.setVisible(len(NAVIGATION[group]) > 1)
        for title, tab in self.group_buttons.items():
            tab.setChecked(title == group)
        for title, tab in self.page_buttons.items():
            tab.setVisible(PAGE_GROUP[title] == group)
            tab.setChecked(title == selected)
        if page == "Meccanica":
            self.running = False
            self.cancel_trial()
            self.assistant.disarm()
            self.assist_drive.stop()
            self.new_preview()
            self.inspector.setCurrentIndex(1)
        elif page in {"Gemello digitale", "Controllo"}:
            self.inspector.setCurrentIndex(0)
        elif page == "Vita":
            self.life_panel.enter()
        elif page == "Movimenti reali":
            self.motion_panel.enter()
        elif page == "Panoramica":
            self.viewport.render(self.twin.data)
            self.overview.set_preview(self.viewport.image)
        elif page == "Risultati":
            self.results.refresh()
        elif page == "Statistiche":
            self.project.refresh()
        elif page == "Guida":
            self.guide.document.setFocus()
        elif page == "Addestramento" and self.training.progress.frame is None:
            if self.training.process.state() == self.training.process.ProcessState.NotRunning:
                self.viewport.render(self.twin.data)
                self.training.live_view.show_idle(self.viewport.image)
        elif page == "Addestramento":
            self.training.present_training_pose(force=True)
            if self.training.process.state() == self.training.process.ProcessState.NotRunning:
                self.training.live_view.finish()
        self.refresh_status()

    def load_scene(self, scene: str) -> None:
        home_pose = "250mm" if scene in HOME_250_SCENES else "pollen"
        params = dict(self.environment_parameters)
        friction_scale = params.pop("sliding_friction_scale")
        candidate = Twin(scene, bank=self.bank, home_pose=home_pose, **params)
        if friction_scale != 1.0:
            for index in range(candidate.model.ngeom):
                name = candidate.model.geom(index).name
                if name in {"left_foot_collision", "right_foot_collision", "floor"} or name.startswith(TERRAIN_PREFIX):
                    candidate.model.geom_friction[index, 0] *= friction_scale
        self.stop_recording()
        self.running = False
        self.sensors.detach()
        self.viewport.use(candidate)
        self.twin = candidate
        self.emotions.use(candidate)
        self.assist_drive = AssistDrive(candidate)
        self.shell_materials = candidate.model.mat_rgba.copy()
        self.apply_color(self.color.currentText())
        self.axes[0].setRange(-0.6 if scene == "roller" else -0.3, 0.6 if scene == "roller" else 0.3)
        self.skill_selector.clear()
        enabled = ["alpha_sitstand", "alpha_ground_pick", "roulade"]
        if scene == "palla":
            enabled = ["ball_kick_left", "ball_kick_right", *enabled]
        elif scene == "roller":
            enabled = ["roller_crouch"]
        for entry in enabled:
            self.skill_selector.addItem(SKILLS[entry], entry)
        measurement = self.twin.measure()
        self.home_measures = measurement
        x, y, z = (value*1000 for value in measurement["aabb_size_m"])
        self.mechanical_stats.setText(
            f"{measurement['mass_kg']*1000:.1f} g · {len(self.twin.motor_names)} attuatori simulati\n"
            f"Ingombro HOME X/Y/Z {x:.1f} / {y:.1f} / {z:.1f} mm"
        )
        self.drive_form.setRowVisible(self.beak, candidate.mouth_slot is not None)
        self.course_controls.setVisible(scene == COURSE_SCENE)
        self.terrain_controls.setVisible(scene == TERRAIN_SCENE)
        self.recenter_camera()
        if scene == TERRAIN_SCENE:
            candidate.terrain_start = self.terrain_start.currentData()
            self.terrain_overview.setChecked(True)
        self.reset()
        self.show_message()

    def apply_environment(self) -> None:
        previous = self.environment_parameters
        self.environment_parameters = self.environment.values()
        try:
            self.load_scene(self.twin.scene_name)
        except (RuntimeError, ValueError, OSError) as exc:
            self.environment_parameters = previous
            self.environment.status.setText(str(exc))
        else:
            self.environment.status.setText("Parametri applicati. Scena ripristinata.")

    def use_training_policy(self, path: Path | None) -> bool:
        previous = self.bank
        try:
            self.bank = PolicyBank.with_walk_candidate(path) if path is not None else self.reference_bank
            self.load_scene("becco")
        except (RuntimeError, ValueError, OSError) as exc:
            self.bank = previous
            self.training.status.setText(str(exc))
            return False
        with QSignalBlocker(self.scene_box):
            self.scene_box.setCurrentIndex(self.scene_box.findData("becco"))
        self.navigate("Controllo")
        if path is not None:
            self.show_message(f"Rete di prova in simulazione · {path.name}")
        return True

    def change_scene(self) -> None:
        try:
            self.load_scene(self.scene_box.currentData())
        except (RuntimeError, ValueError, OSError) as exc:
            with QSignalBlocker(self.scene_box):
                self.scene_box.setCurrentIndex(self.scene_box.findData(self.twin.scene_name))
            self.show_message(exc)

    def apply_color(self, name: str) -> None:
        model = self.twin.model
        for geom in self.viewport.shells:
            material = model.geom_matid[geom]
            if material < 0:
                continue
            if name in SHELL_COLORS:
                color = SHELL_COLORS[name].lstrip("#")
                model.mat_rgba[material, :3] = [int(color[i:i+2], 16)/255 for i in (0, 2, 4)]
            else:
                model.mat_rgba[material] = self.shell_materials[material]

    def reset(self) -> None:
        self.running = False
        self.motion_trial = None
        self.trial_status.clear()
        self.trial_status.hide()
        self.assistant.disarm()
        self.twin.reset()
        self.emotions.reset()
        self.gaze.clear()
        self.audio_reaction = None
        self.accumulated = 0.0
        self.last = perf_counter()
        self.zero_inputs()
        self.beak.setValue(0)
        self.update_mouth()
        for plot in self.plots:
            plot.samples.clear()
            plot.update()
        self.sensors.frame_key = None
        if self.recording is not None:
            self.stop_recording()
        if self.page == "Meccanica":
            self.new_preview()
        self.show_message()
        self.refresh_status()

    def new_preview(self) -> None:
        self.preview = mj.MjData(self.twin.model)
        self.preview.qpos[:] = self.twin.data.qpos
        mj.mj_forward(self.twin.model, self.preview)
        while self.joint_form.rowCount():
            self.joint_form.removeRow(0)
        for index, name in enumerate(self.twin.motor_names):
            low, high = map(degrees, self.twin.model.joint(name).range)
            value = decimal(low, high, 1, "°", 1)
            value.setValue(degrees(self.preview.qpos[self.twin.motor_q[index]]))
            value.valueChanged.connect(lambda angle, index=index: self.preview_joint(index, angle))
            self.joint_form.addRow(name.replace("_", " "), value)

    def preview_joint(self, index: int, angle: float) -> None:
        self.preview.qpos[self.twin.motor_q[index]] = radians(angle)
        mj.mj_forward(self.twin.model, self.preview)

    def update_command(self, _value=None) -> None:
        self.cancel_trial()
        self.emotions.reactions.activity()
        if self.assist_drive.request is not None:
            self.assist_drive.stop()
        self.twin.command(tuple(axis.value() for axis in self.axes),
                          (0, 0, radians(self.head_yaw.value()), 0))

    def update_mouth(self, _value=None) -> None:
        self.cancel_trial()
        self.emotions.reactions.activity()
        if self.twin.mouth_slot is not None:
            self.twin.command_mouth(self.beak.value() / 100)

    def zero_inputs(self) -> None:
        self.drive.release()
        self.assist_drive.stop()
        for axis in self.axes:
            axis.setValue(0)
        self.head_yaw.setValue(0)
        self.update_command()

    def apply_direct_drive(self, command) -> None:
        if self.reactions_protected() or not self.twin.torque or self.twin.policy != self.twin.gait:
            return
        if self.assist_drive.request is not None:
            self.assist_drive.stop()
        for axis, value in zip(self.axes, command, strict=True):
            with QSignalBlocker(axis):
                axis.setValue(value)
        self.emotions.reactions.activity()
        self.twin.command(command, (0, 0, radians(self.head_yaw.value()), 0))

    def assistant_frame(self):
        state = self.twin.state()
        scene = self.twin.scene_name
        return self.sensors.capture(self.twin), f"{SCENE_LABELS[scene]} a {state['time_s']:.2f} s", scene == "palla"

    def assistant_request(self, request, armed: bool) -> tuple[bool, str]:
        if request.action == "stop":
            self.assistant.halt()
            return True, "Comandi azzerati."
        if not armed:
            return False, "Abilita i comandi del simulatore per eseguire questa azione."
        self.zero_inputs()
        try:
            status = self.assist_drive.start(request)
        except ValueError as exc:
            return False, str(exc)
        if status == "mouth_unavailable":
            return False, "Seleziona la scena Becco per azionare la mandibola."
        if status != "accepted":
            return False, "Comando bloccato dal controller. Controlla coppia e postura del gemello."
        if not self.running:
            self.toggle_run()
        if request.action == "mouth":
            with QSignalBlocker(self.beak):
                self.beak.setValue(100 * dict(request.args)["opening"])
        return True, {
            "move": "Marcia richiesta per 1,8 s simulati.",
            "look": "Rotazione della testa richiesta.",
            "sit_stand": "Policy di seduta e rialzata avviata.",
            "mouth": "Comando mandato alla mandibola.",
        }[request.action]

    def walk(self) -> None:
        self.zero_inputs()
        speed = {"roller": 0.55, "contatti": 0.30}.get(self.twin.scene_name, 0.25)
        self.axes[0].setValue(speed)
        if self.twin.torque and not self.running:
            self.toggle_run()

    def start_trial(self, trial_type: type[PushTrial] | type[GetUpTrial]) -> None:
        if not self.trials_available():
            return
        self.reset()
        self.motion_trial = trial_type(self.twin)
        self.recenter_camera()
        self.toggle_run()

    def trials_available(self) -> bool:
        return self.can_start_trial() and self.twin.scene_name in FLAT_TRIAL_SCENES

    def can_start_trial(self) -> bool:
        return self.twin.torque and (self.motion_trial is None or self.motion_trial.result is not None)

    def randomize_course(self) -> None:
        self.course_seed.setValue((self.course_seed.value() + 1 + randbelow(self.course_seed.maximum()))
                                  % (self.course_seed.maximum() + 1))

    def set_course_camera(self, overview: bool) -> None:
        if overview:
            self.viewport.show_course()
        else:
            self.viewport.recenter()

    def change_terrain_start(self) -> None:
        if self.twin.scene_name == TERRAIN_SCENE:
            self.twin.terrain_start = self.terrain_start.currentData()
            self.reset()

    def set_terrain_camera(self, overview: bool) -> None:
        if self.twin.scene_name == TERRAIN_SCENE:
            if overview:
                self.viewport.show_terrain()
            else:
                self.viewport.recenter()

    def recenter_camera(self) -> None:
        with QSignalBlocker(self.course_overview), QSignalBlocker(self.terrain_overview):
            self.course_overview.setChecked(False)
            self.terrain_overview.setChecked(False)
        self.viewport.recenter()

    def start_course(self) -> None:
        if self.prepare_trial_scene(COURSE_SCENE):
            self.motion_trial = CourseTrial(self.twin, self.course_seed.value())
            self.toggle_run()

    def start_lift(self) -> None:
        if self.prepare_trial_scene(LIFT_SCENE):
            self.motion_trial = LiftTrial(self.twin)
            self.toggle_run()

    def reactions_protected(self) -> bool:
        trial = self.motion_trial
        return trial is not None and (trial.result is None or isinstance(trial, LiftTrial) and trial.result.passed)

    def mouse_interaction(self, direction) -> None:
        self.interact_with_duck("pet" if direction is None else "push", direction=direction)

    def cursor_gaze_available(self) -> bool:
        return (self.page in {"Gemello digitale", "Controllo"} and self.twin.torque
                and self.twin.policy == self.twin.gait and not self.reactions_protected())

    def toggle_cursor_gaze(self, enabled: bool) -> None:
        self.refresh_cursor_gaze()
        if enabled and self.cursor_gaze_available() and not self.running:
            self.toggle_run()

    def refresh_cursor_gaze(self) -> None:
        available = self.cursor_gaze_available()
        self.gaze_button.setVisible(self.page in {"Gemello digitale", "Controllo"})
        self.gaze_button.setEnabled(available)
        self.viewport.track_pointer(available and self.gaze_button.isChecked())
        if not available:
            self.gaze.clear()

    def cursor_gaze(self) -> tuple[float, float] | None:
        if not self.cursor_gaze_available():
            return None
        point = None
        if self.gaze_button.isChecked():
            forward = self.twin.data.xmat[self.twin.trunk].reshape(3, 3)[:, 0]
            point = self.viewport.target_under_cursor(self.twin.eye_position(), forward)
        return self.gaze.step(self.twin, point)

    def refresh_mouse_play(self) -> None:
        available = self.page in {"Gemello digitale", "Controllo"} and self.emotions.available(
            self.reactions_protected()
        )
        self.mouse_game.setEnabled(available)
        active = available and self.mouse_game.isChecked()
        self.viewport.set_mouse_play(self.mouse_interaction if active else None)
        hint = ("Clic sul paperotto per accarezzarlo. Trascina per spingerlo."
                if active else "Trascina per ruotare · Tasto destro per spostare · Rotella per zoom")
        if self.viewport_hint.text() != hint:
            self.viewport_hint.setText(hint)
        self.refresh_cursor_gaze()

    def interact_with_duck(self, action: str | Emotion, *, direction=None) -> None:
        protected = self.reactions_protected()
        if not self.emotions.available(protected):
            return
        if not self.running:
            self.zero_inputs()
            self.toggle_run()
        self.emotions.request(action, direction=direction)
        self.emotions.refresh(protected)

    def prepare_trial_scene(self, scene: str) -> bool:
        if not self.can_start_trial():
            return False
        previous = self.twin
        index = self.scene_box.findData(scene)
        if self.scene_box.currentIndex() == index:
            self.change_scene()
        else:
            self.scene_box.setCurrentIndex(index)
        # A fresh model also restores the actuator dynamics written by BAM.
        return self.twin is not previous and self.twin.scene_name == scene

    @staticmethod
    def trial_name(trial: PushTrial | GetUpTrial | CourseTrial | LiftTrial) -> str:
        if isinstance(trial, LiftTrial):
            return "Prova di presa"
        if isinstance(trial, CourseTrial):
            return "Percorso a ostacoli"
        return "Prova di rialzata" if isinstance(trial, GetUpTrial) else "Prova di spinta"

    def cancel_trial(self) -> None:
        trial = self.motion_trial
        if trial is not None and trial.result is None:
            if isinstance(trial, (GetUpTrial, CourseTrial)):
                self.twin.policy = self.twin.gait
            if isinstance(trial, LiftTrial):
                self.twin.command()
            self.motion_trial = None
            state = "interrotto" if isinstance(trial, CourseTrial) else "interrotta"
            self.trial_status.setText(f"{self.trial_name(trial)} {state}")
            self.refresh_status()

    def refresh_trial_status(self) -> None:
        trial = self.motion_trial
        if trial is None:
            return
        if trial.result is None and not self.running:
            message = f"{self.trial_name(trial)} in pausa"
        elif isinstance(trial, CourseTrial):
            message = self.course_message(trial)
        elif isinstance(trial, GetUpTrial):
            message = self.getup_message(trial)
        elif isinstance(trial, LiftTrial):
            message = self.lift_message(trial)
        else:
            message = self.push_message(trial)
        if self.trial_status.text() != message:
            self.trial_status.setText(message)
        self.trial_status.setVisible(self.page in {"Gemello digitale", "Controllo"})

    @staticmethod
    def lift_message(trial: LiftTrial) -> str:
        if trial.result is not None:
            result = trial.result
            if result.passed:
                return (f"Oggetto sollevato e trattenuto · {result.final_clearance_m * 1000:.1f} mm dal banco"
                        f" · tenuta continua {result.held_s:.2f} s")
            return (f"Sollevamento non confermato · picco {max(0, result.peak_clearance_m * 1000):.1f} mm"
                    f" · tenuta finale {result.held_s:.2f} s")
        if trial.phase == "hold":
            clearance = trial.samples[-1].clearance_m * 1000
            return f"Oggetto tra le due parti del becco · {clearance:.1f} mm dal banco"
        return {"approach": "Avvicinamento al banco · becco aperto",
                "grip": "Chiusura del becco sull’oggetto",
                "lift": "Sollevamento · verifica dei contatti"}[trial.phase]

    @staticmethod
    def course_message(trial: CourseTrial) -> str:
        travelled = max(0.0, min(FINISH_M, trial.samples[-1].trunk_m[0]))
        detail = (f"{travelled:.2f} / {FINISH_M:.2f} m · {len(trial.crossed)}/{len(OBSTACLES)} ostacoli · "
                  f"{len(trial.pushes)} spinte · seme {trial.seed}")
        if trial.result is not None:
            result = trial.result
            if result.issues:
                title = "Percorso incompleto · " + result.issues[0]
            elif result.recoveries:
                title = f"Traguardo raggiunto · {len(result.recoveries)} rialzate · {result.advance_after_rise_m:.2f} m dopo l’ultima"
            else:
                title = "Traguardo raggiunto · nessuna caduta in questa corsa"
        elif trial.phase == "push":
            push = trial.pushes[-1]
            side = "sinistra" if push.lateral_force_n > 0 else "destra"
            title = f"Spinta a {side} · {abs(push.lateral_force_n):.2f} N per {push.duration_s:.2f} s"
        else:
            title = {
                "balance": "Stabilizzazione dalla posa HOME",
                "walk": "Marcia verso il traguardo",
                "settle": "Assestamento dopo la spinta",
                "rise": "Caduta rilevata · rialzata in corso",
                "turn": "In piedi · riallineamento alla corsia" if trial.recoveries else "Riallineamento alla corsia",
                "resume": "In piedi · ripartenza",
            }[trial.phase]
        return f"{title}\n{detail}"

    @staticmethod
    def push_message(trial: PushTrial) -> str:
        if trial.result is not None:
            result = trial.result
            if result.issues:
                status = "Prova fuori soglia · " + ", ".join(result.issues)
            else:
                status = f"Equilibrio recuperato in {result.recovery_after_pulse_s:.2f} s"
            detail = (f"Marcia {result.before_mps:.3f} → {result.after_mps:.3f} m/s · "
                      f"picco {result.peak_tilt_deg:.1f}° · {result.alternating_steps_after} appoggi alternati")
            return f"{status}\n{detail}"
        if trial.phase == "push":
            return f"Spinta laterale verso sinistra · {FORCE_N:.1f} N per {PULSE_S:.2f} s"
        if trial.phase == "recovery":
            return f"Recupero in osservazione · inclinazione {trial.samples[-1].tilt_deg:.1f}°"
        if trial.phase == "walk":
            return f"Marcia verso la spinta · comando {TARGET_MPS:.2f} m/s"
        return "Stabilizzazione dalla posa HOME"

    @staticmethod
    def getup_message(trial: GetUpTrial) -> str:
        result = trial.result
        if result is not None:
            if result.issues:
                status = "Prova di rialzata fuori soglia · " + ", ".join(result.issues)
                return f"{status}\nPicco di inclinazione {result.peak_tilt_deg:.1f}°"
            return (f"Si è rialzato in {result.rise_s:.2f} s dal contatto a terra\n"
                    f"Ripartenza {result.walked_m:.2f} m · {result.final_speed_mps:.3f} m/s · "
                    f"{result.alternating_steps_final_s} appoggi alternati")
        if trial.phase == "push":
            return f"Spinta per la caduta · {GETUP_FORCE_N:.1f} N per {GETUP_PULSE_S:.2f} s"
        if trial.phase == "fall":
            return "Caduta in corso · rilevamento del contatto con il pavimento"
        if trial.phase == "rise":
            sample = trial.samples[-1]
            phase = "A terra · rialzata con VelStand Pollen" if sample.fallen else "Rialzata con VelStand Pollen"
            return f"{phase} · inclinazione {sample.tilt_deg:.1f}°"
        if trial.phase == "resume":
            return "In piedi · ripartenza a 0.25 m/s in verifica"
        if trial.phase == "walk":
            return "Marcia prima della caduta"
        return "Stabilizzazione dalla posa HOME"

    def run_skill(self) -> None:
        try:
            self.zero_inputs()
            skill = self.skill_selector.currentData()
            self.twin.trigger(skill)
            if skill == "alpha_ground_pick" and self.twin.mouth_slot is not None:
                with QSignalBlocker(self.beak):
                    self.beak.setValue(0)
        except (ValueError, KeyError) as exc:
            self.show_message(exc)
        else:
            self.show_message()
            if self.twin.torque and not self.running:
                self.toggle_run()
            self.refresh_drive()

    def cut_torque(self) -> None:
        self.assistant.halt()
        self.twin.cut_torque()
        self.emotions.reset()
        self.refresh_status()

    def toggle_run(self) -> None:
        self.running = not self.running
        if not self.running:
            self.assistant.disarm()
            if self.assist_drive.request is not None:
                self.zero_inputs()
        elif self.drive.source == "keyboard" and self.page in {"Gemello digitale", "Controllo"}:
            self.viewport.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.last = perf_counter()
        self.accumulated = 0.0
        self.viewport.remember_pose(self.twin.data)
        self.refresh_status()

    def step_once(self) -> None:
        try:
            self.simulate_step()
        except (RuntimeError, ValueError, FloatingPointError) as exc:
            self.on_error(exc)

    def simulate_step(self) -> None:
        trial = self.motion_trial
        protected = self.reactions_protected()
        if trial is not None and trial.result is None:
            previous_phase = trial.phase
            trial.step()
            if isinstance(trial, (CourseTrial, LiftTrial)) and trial.result is not None:
                self.running = False
            if trial.phase != previous_phase:
                self.prev_view_status = 0.0
                with QSignalBlocker(self.axes[0]):
                    self.axes[0].setValue(float(self.twin.twist[0]))
                self.refresh_status()
        else:
            self.assist_drive.tick()
            self.emotions.step(protected, gaze=self.cursor_gaze())
        self.emotions.observe(protected)
        reaction = self.emotions.reactions
        signature = reaction.emotion, reaction.reason
        if signature != self.audio_reaction:
            self.audio_reaction = signature
            if self.page in {"Gemello digitale", "Controllo"}:
                self.sim_audio.offer(REACTION_SOUND.get(reaction.emotion))
        self.capture_state()

    def capture_state(self) -> None:
        state = self.twin.state()
        peak = max(abs(value) for value in state["torque_nm"])
        t = state["time_s"]
        for plot, value in zip(self.plots, (state["xyz_m"][2], state["velocity_trunk_mps"][0], peak)):
            plot.append(t, value)
        if self.writer:
            self.writer.writerow([
                t, self.twin.scene_name, state["policy"], *state["xyz_m"], *state["center_of_mass_m"],
                *state["velocity_trunk_mps"], state["upright"], state["contacts"],
                state["positive_mechanical_work_j"], state["negative_mechanical_work_j"],
                *state["joint_rad"], *state["joint_rad_s"], *state["torque_nm"],
                *state["requested_twist"], *state["policy_twist"],
                self.emotions.reactions.emotion.value, self.emotions.reactions.reason,
            ])

    def toggle_record(self) -> None:
        if self.recording is not None:
            self.stop_recording()
            return
        name, _ = QFileDialog.getSaveFileName(self, "Registra telemetria", str(PROFILE / "telemetria.csv"),
                                            "Fogli CSV (*.csv)")
        if name:
            try:
                self.start_recording(Path(name))
            except OSError as exc:
                self.show_message(exc)

    def start_recording(self, path: Path) -> None:
        self.recording = path.open("w", newline="", encoding="utf-8")
        self.writer = csv.writer(self.recording)
        self.writer.writerow([
            "time_s", "scene", "policy", "root_x_m", "root_y_m", "root_z_m", "com_x_m", "com_y_m",
            "com_z_m", "vx_mps", "vy_mps", "vz_mps", "upright", "contacts",
            "positive_mechanical_work_j", "negative_mechanical_work_j",
            *(f"{name}_{unit}" for unit in ("rad", "rad_s", "Nm") for name in self.twin.motor_names),
            "requested_vx_mps", "requested_vy_mps", "requested_yaw_rad_s",
            "policy_vx_mps", "policy_vy_mps", "policy_yaw_rad_s",
            "emotion", "emotion_reason",
        ])
        self.record_toggle.setText("Termina registrazione")
        self.record_status.setText(str(path))

    def stop_recording(self) -> None:
        if self.recording is not None:
            self.recording.close()
            self.recording, self.writer = None, None
            self.record_toggle.setText("Registra CSV")
            self.record_status.setText("Registrazione salvata")

    def refresh_status(self) -> None:
        status = "Coppia disinserita" if not self.twin.torque else "In esecuzione" if self.running else "Pausa"
        self.status.setText(status)
        self.play_button.setText("Pausa" if self.running else "Avvia")
        self.step_button.setEnabled(not self.running)
        self.skill_button.setEnabled(self.twin.torque)
        available = self.trials_available()
        self.push_button.setEnabled(available)
        self.getup_button.setEnabled(available)
        self.course_button.setEnabled(self.can_start_trial())
        self.lift_button.setEnabled(self.can_start_trial())
        self.course_seed.setEnabled(self.can_start_trial())
        self.course_randomize.setEnabled(self.can_start_trial())
        self.emotions.refresh(self.reactions_protected())
        self.refresh_mouse_play()
        self.refresh_drive()
        self.refresh_trial_status()
        if self.page == "Panoramica":
            self.overview.refresh(SCENE_LABELS[self.twin.scene_name], self.twin, self.home_measures, self.running)

    def on_error(self, error) -> None:
        self.running = False
        self.cancel_trial()
        self.assistant.disarm()
        self.emotions.reset()
        self.stop_recording()
        self.show_message(error)
        self.refresh_status()

    def advance_simulation(self, clock: float) -> None:
        increment = clock - self.last
        self.last = clock
        if self.running:
            self.accumulated = min(0.16, self.accumulated + increment)
            while self.running and self.accumulated >= STEP_SECONDS:
                self.viewport.remember_pose(self.twin.data)
                self.simulate_step()
                self.accumulated -= STEP_SECONDS

    def update_loop(self) -> None:
        clock = perf_counter()
        if self.page == "Vita":
            self.last = clock
            self.life_panel.advance(clock)
            return
        if self.page == "Movimenti reali":
            self.last = clock
            self.motion_panel.advance(clock)
            return
        try:
            self.advance_simulation(clock)
            if self.page == "Sensori" and clock - self.prev_sensors >= 1/15:
                self.prev_sensors = clock
                self.sensors.refresh(self.twin)
            if self.page == "Panoramica" and clock - self.prev_overview >= 0.25:
                self.prev_overview = clock
                self.refresh_status()
        except (RuntimeError, ValueError, OSError, FloatingPointError) as exc:
            self.on_error(exc)

    def update_viewport(self) -> None:
        if self.page == "Vita":
            if self.life_panel.isVisible() and not self.isMinimized():
                self.life_panel.present(perf_counter())
            return
        if self.page == "Movimenti reali":
            if self.motion_panel.isVisible() and not self.isMinimized():
                self.motion_panel.present(perf_counter())
            return
        if self.stack.currentIndex() != 0 or not self.viewport.isVisible() or self.isMinimized():
            return
        inspection = self.page == "Meccanica"
        try:
            clock = perf_counter()
            interval = viewport_interval_ms(self.screen().refreshRate())
            if self.frame_timer.interval() != interval:
                self.frame_timer.setInterval(interval)
            self.advance_simulation(clock)
            view = self.preview if inspection else self.twin.data
            if self.running and not inspection:
                view = self.viewport.between_steps(view, self.accumulated / STEP_SECONDS)
            trial = self.motion_trial
            direction = trial.direction if trial is not None and trial.phase == "push" and self.running else None
            if self.running and self.emotions.push_ticks:
                direction = self.emotions.push_direction
            self.viewport.render(view, inspection=inspection, push_direction=direction)
            if clock - self.prev_view_status >= 0.1:
                self.prev_view_status = clock
                self.refresh_view_details(inspection)
        except (RuntimeError, ValueError, OSError, FloatingPointError) as exc:
            self.on_error(exc)

    def refresh_view_details(self, inspection: bool = False) -> None:
        self.refresh_trial_status()
        self.refresh_mouse_play()
        self.refresh_drive()
        if inspection:
            self.live.setText("Posa di ispezione · modifiche isolate dalla dinamica")
            return
        state = self.twin.state()
        mouth = f" · Becco {degrees(self.twin.data.joint('mouth').qpos[0]):.1f}°" if self.twin.mouth_slot is not None else ""
        self.live.setText(
            f"{state['policy']}    {state['time_s']:.2f} s    "
            f"Z {state['xyz_m'][2]:.3f} m    {state['contacts']} contatti    "
            f"Lavoro + {state['positive_mechanical_work_j']:.2f} J{mouth}"
        )

    def refresh_drive(self) -> None:
        manual = self.drive.source == "manual"
        self.walk_button.setEnabled(self.twin.torque and manual)
        for axis in self.axes:
            axis.setEnabled(manual)
        allowed = (self.twin.torque and not self.reactions_protected() and self.twin.policy == self.twin.gait
                   and self.assist_drive.request is None)
        visible = self.page in {"Gemello digitale", "Controllo"}
        self.drive.mode.setVisible(visible)
        self.drive.context(visible=visible, allowed=allowed, running=self.running)

    def closeEvent(self, event) -> None:
        if self.training.process.state() != self.training.process.ProcessState.NotRunning:
            self.show_message("Attendi la fine del compito in Addestramento. Puoi fermare il PPO al prossimo checkpoint.")
            event.ignore()
            return
        if any(panel.busy for panel in (self.diagnostics, self.manufacturing, self.runtime_panel, self.electronics)):
            self.show_message("Attendere la fine della verifica o esportazione in corso.")
            event.ignore()
            return
        if self.life_panel.pending is not None:
            if self.page != "Vita":
                self.navigate("Vita")
            event.ignore()
            return
        if self.assistant.busy:
            self.assistant.disarm()
            if self.assistant.recording_stop is not None:
                self.assistant.recording_stop.set()
            self.show_message("Attendere la fine del compito corrente dell'assistente.")
            event.ignore()
            return
        self.timer.stop()
        self.frame_timer.stop()
        self.drive.close()
        self.assistant.shutdown()
        self.stop_recording()
        self.sensors.detach()
        self.training.live_view.viewport.close_renderer()
        self.life_panel.close_resources()
        self.sim_audio.close()
        self.viewport.close_renderer()
        self.motion_panel.leave()
        super().closeEvent(event)


def main() -> int:
    from desktop.launcher import main as launch

    return launch(Studio)


if __name__ == "__main__":
    raise SystemExit(main())
