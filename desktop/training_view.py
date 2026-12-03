"""Draw poses received from the real PPO environment in Studio."""

from dataclasses import dataclass
from math import acos, ceil, degrees
from time import perf_counter

import mujoco as mj
import numpy as np
from PySide6.QtCore import QRectF, QTimer, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QVBoxLayout, QWidget

from desktop.viewport import Viewport
from desktop.widgets import Plot, button, label
from simulation.policies import CONTROL_HZ
from simulation.twin import Twin
from training.pose_stream import PoseBatch


METRICS = {
    "reward": ("Ricompensa media per episodio", "", (-1.0, 0.0)),
    "velocity_error": ("Errore di velocità XY del task", "m/s", (0.0, 0.1)),
    "episode_steps": ("Durata media episodio", "passi", (0.0, 10.0)),
}


class TrainingChart(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.iterations: list[dict] = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.metric = QComboBox()
        self.metric.setAccessibleName("Misura di addestramento")
        self.metric.setMaximumWidth(260)
        for field, (description, _, _) in METRICS.items():
            self.metric.addItem(description, field)
        layout.addWidget(self.metric)
        self.plot = Plot("", "", "#ffba62", (-1.0, 0.0), time_unit="iter.")
        layout.addWidget(self.plot)
        self.metric.currentIndexChanged.connect(self.update_plot)
        self.hide()

    def set_iterations(self, rows: list[dict]) -> None:
        self.iterations = rows
        self.setVisible(bool(rows))
        self.update_plot()

    def update_plot(self) -> None:
        metric = self.metric.currentData()
        values = [(i + 1, row[metric]) for i, row in enumerate(self.iterations) if metric in row]
        self.plot.setVisible(bool(values))
        if values:
            self.plot.title, self.plot.unit, self.plot.limits = METRICS[metric]
            self.plot.show_series(values)


def recent_event(sample: dict, step: int) -> tuple[str, str] | None:
    events = sample.get("events")
    if events is None:
        return None
    reset, push = events["reset_step"], events["push_step"]
    if reset and reset >= push and step - reset <= 24:
        reason = "durata massima" if events["reset_timeout"] else "fine anticipata"
        return "R", f"Nuovo episodio · {reason}"
    if push and step - push <= 24:
        return "S", "Spinta del simulatore"
    return None


@dataclass(frozen=True)
class Preview:
    frame: PoseBatch | dict
    count: int
    selected: int | None

    @property
    def step(self) -> int:
        return self.frame.step if isinstance(self.frame, PoseBatch) else self.frame["step"]

    @property
    def environments(self) -> int:
        return self.frame.environments if isinstance(self.frame, PoseBatch) else self.frame["environments"]

    def sample(self, index: int) -> dict:
        if isinstance(self.frame, PoseBatch):
            return self.frame.sample(index)
        samples = self.frame.get("samples")
        return samples[index] if samples else self.frame

    @property
    def columns(self) -> int:
        if self.count <= 4:
            return 2
        return 8 if self.count <= 64 else 16


class TrainingGrid(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(320, 260)
        self.setAccessibleName("Griglia degli ambienti CUDA")
        self.setToolTip("R · Nuovo episodio\nS · Spinta del simulatore")
        self.images = []
        self.events = []
        self.columns = 2

    def show_batch(self, images, preview: Preview) -> None:
        self.images = images
        self.columns = preview.columns
        self.events = [recent_event(preview.sample(i), preview.step) for i in range(len(images))]
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#121b25"))
        if not self.images:
            return
        rows = ceil(len(self.images) / self.columns)
        aspect = self.images[0].width() / self.images[0].height()
        width = min(self.width() / self.columns, self.height() * aspect / rows)
        height = width / aspect
        left = (self.width() - width * self.columns) / 2
        top = (self.height() - height * rows) / 2
        font = painter.font()
        font.setPixelSize(10 if width < 90 else 12)
        painter.setFont(font)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        for i, (image, event) in enumerate(zip(self.images, self.events, strict=True)):
            tile = QRectF(left + (i % self.columns) * width, top + (i // self.columns) * height, width, height)
            tile.adjust(1, 1, -1, -1)
            painter.drawImage(tile, image)
            if event:
                painter.setPen(QPen(QColor("#ffd080" if event[0] == "R" else "#8edfff"), 2))
                painter.drawRect(tile.adjusted(1, 1, -1, -1))
            mark = f"{i + 1} {event[0]}" if event else str(i + 1)
            text_width = min(tile.width(), painter.fontMetrics().horizontalAdvance(mark) + 8)
            corner = QRectF(tile.x(), tile.y(), text_width, 15)
            painter.fillRect(corner, QColor(15, 23, 31, 205))
            painter.setPen(QColor("#eef4fa"))
            painter.drawText(corner, Qt.AlignmentFlag.AlignCenter, mark)


class TrainingView(QWidget):
    def __init__(self, scene: str = "piano", *, parallel: bool = False) -> None:
        super().__init__()
        self.viewport = Viewport()
        self.viewport.setMinimumSize(320, 260)
        self.caption = label("In attesa della prima posa del simulatore.", "muted")
        self.caption.setWordWrap(True)
        self.twin = None
        self.scene = scene
        self.parallel = parallel
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.draw_live)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.caption)
        layout.addWidget(self.viewport, 1)
        self.grid = TrainingGrid()
        if parallel:
            layout.addWidget(self.grid, 1)
        else:
            self.grid.setParent(self)
        self.reset()

    def reset(self) -> None:
        self.timer.stop()
        self.latest: Preview | None = None
        self.drawing: Preview | None = None
        self.drawn: Preview | None = None
        self.next_draw = 0.0
        self.tile_index = 0
        self.ended = False
        self.last_step = 0
        self.last_environment = 1
        self.grid_frames_shown = 0
        self.frames_shown = 0
        self.first_angles = None
        self.max_joint_delta = 0.0
        self.viewport.setVisible(False)
        self.grid.hide()
        self.grid.images = []
        self.grid.events = []
        self.viewport.setEnabled(True)
        self.caption.setText("In attesa della prima posa del simulatore.")

    def show_idle(self, image) -> None:
        self.caption.setText("Vista del gemello · avvia la sessione per vedere gli ambienti CUDA")
        self.viewport.image = image.copy()
        self.viewport.setEnabled(False)
        self.viewport.show()
        self.viewport.update()

    def setup_model(self) -> None:
        if self.twin is None:
            self.twin = Twin(self.scene, forward_tracking=False)
            self.viewport.use(self.twin)
            self.extra_joints = {joint.name: int(joint.qposadr[0]) for joint in
                                 (self.twin.model.joint(i) for i in range(self.twin.model.njnt))
                                 if joint.type[0] == mj.mjtJoint.mjJNT_HINGE and joint.name not in self.twin.names}

    def present(self, frame: dict, caption: str = "", *, force: bool = False) -> None:
        step = frame["step"]
        if step <= self.last_step and not force:
            return
        self.setup_model()
        angles = self.set_pose(frame)
        self.note_visible_pose(step, frame.get("environment", 1), angles)
        self.caption.setText(caption or f"In diretta · passo PPO {step}")
        if self.isVisible():
            self.viewport.show()
            self.viewport.render(self.twin.data)
            self.frames_shown += 1

    def note_visible_pose(self, step: int, environment: int, angles: np.ndarray) -> None:
        self.last_step = step
        self.last_environment = environment
        if self.first_angles is None:
            self.first_angles = angles.copy()
        self.max_joint_delta = max(self.max_joint_delta, float(np.max(np.abs(angles - self.first_angles))))

    def present_live(self, frame: PoseBatch | dict, count: int, selected: int | None, *, force=False) -> None:
        preview = Preview(frame, count, 0 if count == 1 else selected)
        if self.latest is not None and preview.step <= self.latest.step and not force:
            return
        self.latest = preview
        if force:
            self.timer.stop()
            self.drawing = None
            self.drawn = None
            self.next_draw = 0.0
        self.schedule_live()

    def schedule_live(self) -> None:
        if (self.isVisible() and self.latest is not None and self.latest is not self.drawn
                and not self.timer.isActive()):
            wait = max(0, ceil((self.next_draw - perf_counter()) * 1000))
            self.timer.start(wait)

    def draw_live(self) -> None:
        if not self.isVisible() or self.latest is None:
            return
        try:
            self.setup_model()
            if self.drawing is None:
                self.drawing = self.latest
                self.tile_index = 0
                now = perf_counter()
                count = self.drawing.count if self.drawing.selected is None else 1
                period = 0.10 if count <= 4 else 0.12 if count <= 32 else 0.15 if count <= 64 else 0.20
                self.next_draw = now + period
            preview = self.drawing
            if preview.selected is None and not self.draw_grid_slice(preview):
                self.timer.start(5)
                return
            index = preview.selected or 0
            sample = preview.sample(index)
            angles = self.set_pose(sample)
            if preview.selected is not None:
                self.viewport.render(self.twin.data)
            self.grid.setVisible(preview.selected is None)
            self.viewport.setVisible(preview.selected is not None)
            self.note_visible_pose(preview.step, index + 1, angles)
            self.frames_shown += 1
            self.drawn, self.drawing = preview, None
            self.update_live_caption(preview, sample)
        except (IndexError, KeyError, RuntimeError, TypeError, ValueError) as exc:
            self.drawn, self.drawing = self.latest, None
            self.caption.setText(f"Vista della sessione non disponibile. {exc}")
        self.schedule_live()

    def draw_grid_slice(self, preview: Preview) -> bool:
        columns = preview.columns
        rows = ceil(preview.count / columns)
        width = self.viewport.buffer_width // columns
        height = self.viewport.buffer_height // rows
        dense = preview.count > 4
        tile = (width, min(height, int(width * 0.85)) if dense else height)
        start = self.tile_index
        deadline = perf_counter() + 0.007

        def states():
            while self.tile_index < preview.count and (self.tile_index == start or perf_counter() < deadline):
                self.set_pose(preview.sample(self.tile_index))
                yield self.twin.data
                self.tile_index += 1

        self.viewport.render_grid_tiles(states(), start, columns, tile, dense=dense)
        if self.tile_index < preview.count:
            return False
        self.grid.show_batch(self.viewport.read_grid(columns, preview.count, tile), preview)
        self.grid_frames_shown += 1
        return True

    def update_live_caption(self, preview: Preview, sample: dict) -> None:
        prefix = "Ultima posa ricevuta" if self.ended else "In diretta"
        if preview.selected is None:
            scope = f"{preview.count} ambienti di {preview.environments}"
            detail = " · R Nuovo episodio · S Spinta" if "events" in sample else ""
        else:
            scope = f"ambiente {preview.selected + 1} di {preview.environments}"
            detail = f" · x {sample['root'][0]:+.2f} m"
            event = recent_event(sample, preview.step)
            if event:
                detail += f" · {event[1]}"
        self.caption.setText(f"{prefix} · {scope} · passo PPO {preview.step}{detail}")

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.schedule_live()

    def hideEvent(self, event) -> None:
        self.timer.stop()
        self.drawing = None
        super().hideEvent(event)

    def set_pose(self, frame: dict) -> np.ndarray:
        root = np.asarray(frame["root"], dtype=float)
        joints = frame["joints"]
        angles = np.asarray([joints[name] for name in self.twin.names], dtype=float)
        if root.shape != (7,) or not np.isfinite(root).all() or not np.isfinite(angles).all():
            raise ValueError("Posa PPO incompatibile con il modello di visualizzazione.")
        twin = self.twin
        data = twin.data
        data.qpos[twin.root_q:twin.root_q + 7] = root
        data.qpos[twin.qpos] = angles
        for name, address in self.extra_joints.items():
            data.qpos[address] = joints.get(name, twin.model.qpos0[address])
        # A pose from PPO needs kinematics and lighting for the renderer.
        # Running forward dynamics here would also compute unrelated contacts and constraints.
        mj.mj_kinematics(twin.model, data)
        mj.mj_comPos(twin.model, data)
        mj.mj_camlight(twin.model, data)
        return angles

    def finish(self) -> None:
        self.ended = True
        if self.drawn is not None:
            self.update_live_caption(self.drawn, self.drawn.sample(self.drawn.selected or 0))
        self.schedule_live()


class CheckpointPlayback(QDialog):
    def __init__(self, report: dict, parent: QWidget) -> None:
        super().__init__(parent)
        trials = report["trials"]
        if "baseline" not in report or not trials:
            raise ValueError("Il rapporto deve contenere due checkpoint e le loro traiettorie.")
        for trial in trials:
            poses = trial["poses"]
            if not poses["baseline"] or len(poses["baseline"]) != len(poses["candidate"]):
                raise ValueError("Il rapporto contiene traiettorie incomplete.")
        self.setWindowTitle("Confronto fra checkpoint · stessa prova MuJoCo")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.resize(1050, 480)
        self.trials = trials
        self.model_names = {"baseline": report["baseline"]["model"], "candidate": report["model"]}
        self.views = {key: TrainingView("becco") for key in ("baseline", "candidate")}
        layout = QVBoxLayout(self)
        controls = QHBoxLayout()
        self.condition = QComboBox()
        for trial in trials:
            self.condition.addItem(f"Avanti richiesto {trial['target_mps']:.2f} m/s")
        controls.addWidget(self.condition)
        self.pause_button = button("Pausa", self.toggle_pause)
        controls.addWidget(self.pause_button)
        self.position = label("", "muted")
        controls.addWidget(self.position)
        controls.addStretch()
        layout.addLayout(controls)
        row = QHBoxLayout()
        for view in self.views.values():
            row.addWidget(view, 1)
        layout.addLayout(row, 1)
        self.index = 0
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.advance)
        self.condition.currentIndexChanged.connect(self.change_condition)
        self.timer.start(40)

    def toggle_pause(self) -> None:
        if self.timer.isActive():
            self.timer.stop()
            self.pause_button.setText("Riproduci")
        else:
            self.timer.start()
            self.pause_button.setText("Pausa")

    def change_condition(self) -> None:
        self.rewind()
        self.advance()

    def rewind(self) -> None:
        self.index = 0
        for view in self.views.values():
            view.reset()

    def advance(self) -> None:
        trial = self.trials[self.condition.currentIndex()]
        if self.index >= len(trial["poses"]["candidate"]):
            self.rewind()
        try:
            for key, view in self.views.items():
                values = trial[key]
                frame = trial["poses"][key][self.index]
                which = self.model_names[key]
                speed = values["forward_speed_mps"]
                error = abs(speed - trial["target_mps"])
                tilt = degrees(acos(max(-1.0, min(1.0, values["minimum_upright"]))))
                steps = values["touchdowns"]
                panel = (f"{which} · {speed:.3f} m/s · scarto {error:.3f} m/s\n"
                         f"{values['distance_forward_m']:.2f} m percorsi · appoggi {steps['left']} sin. / "
                         f"{steps['right']} des. · inclinazione max {tilt:.1f}°")
                view.present(frame, panel)
        except (KeyError, RuntimeError, TypeError, ValueError) as exc:
            self.timer.stop()
            self.pause_button.setEnabled(False)
            self.position.setText(f"Traiettoria non riproducibile. {exc}")
            return
        self.position.setText(f"{frame['step'] / CONTROL_HZ:.2f} / {values['elapsed_sim_s']:.2f} s simulati")
        self.index += 1

    def closeEvent(self, event) -> None:
        self.timer.stop()
        for view in self.views.values():
            view.viewport.close_renderer()
        super().closeEvent(event)
