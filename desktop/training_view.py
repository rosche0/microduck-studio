"""Draw poses received from the real PPO environment in Studio."""

from math import acos, degrees

import mujoco as mj
import numpy as np
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QComboBox, QDialog, QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from desktop.viewport import Viewport
from desktop.widgets import Plot, button, label
from simulation.policies import CONTROL_HZ
from simulation.twin import Twin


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


class TrainingView(QWidget):
    def __init__(self, scene: str = "piano", *, parallel: bool = False) -> None:
        super().__init__()
        self.viewport = Viewport()
        self.viewport.setMinimumSize(320, 260)
        self.caption = label("In attesa della prima posa del simulatore.", "muted")
        self.caption.setWordWrap(True)
        self.twin = None
        self.scene = scene
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.caption)
        layout.addWidget(self.viewport, 1)
        self.tiles = []
        self.grid = QWidget(self)
        if parallel:
            mosaic = QGridLayout(self.grid)
            mosaic.setContentsMargins(0, 0, 0, 0)
            mosaic.setSpacing(6)
            for index in range(4):
                tile = Viewport()
                tile.setMinimumSize(140, 90)
                tile.setEnabled(False)
                panel = QVBoxLayout()
                panel.setSpacing(3)
                panel.addWidget(label(f"Ambiente {index + 1}", "muted"))
                panel.addWidget(tile, 1)
                mosaic.addLayout(panel, index // 2, index % 2)
                mosaic.setRowStretch(index // 2, 1)
                mosaic.setColumnStretch(index % 2, 1)
                self.tiles.append(tile)
            layout.addWidget(self.grid, 1)
        self.reset()

    def reset(self) -> None:
        self.last_step = 0
        self.last_environment = 1
        self.grid_frames_shown = 0
        self.frames_shown = 0
        self.first_angles = None
        self.max_joint_delta = 0.0
        self.viewport.setVisible(False)
        self.grid.hide()
        self.viewport.setEnabled(True)
        self.caption.setText("In attesa della prima posa del simulatore.")

    def show_idle(self, image) -> None:
        self.caption.setText("Vista del gemello · avvia la sessione per vedere gli ambienti CUDA")
        self.viewport.image = image.copy()
        self.viewport.setEnabled(False)
        self.viewport.show()
        self.viewport.update()

    def present(self, frame: dict, caption: str = "", *, together: bool = False, force: bool = False) -> None:
        step = frame["step"]
        if step <= self.last_step and not force:
            return
        if self.twin is None:
            self.twin = Twin(self.scene, forward_tracking=False)
            self.viewport.use(self.twin)
            self.by_name = {joint.name: int(joint.qposadr[0]) for joint in
                            (self.twin.model.joint(i) for i in range(self.twin.model.njnt))
                            if joint.type[0] == mj.mjtJoint.mjJNT_HINGE}
        angles = self.set_pose(frame)
        self.last_step = step
        self.last_environment = frame.get("environment", 1)
        if self.first_angles is None:
            self.first_angles = angles.copy()
        self.max_joint_delta = max(self.max_joint_delta, float(np.max(np.abs(angles - self.first_angles))))
        samples = frame.get("samples", [])[:len(self.tiles)] if together else []
        scope = (f"{len(samples)} ambienti di {frame['environments']}" if samples
                 else f"ambiente {self.last_environment} di {frame['environments']}")
        self.caption.setText(caption or f"In diretta · {scope} · passo PPO {step}")
        if not self.isVisible():
            return
        self.grid.setVisible(bool(samples))
        self.viewport.setVisible(not samples)
        if samples:
            for tile, image in zip(self.tiles, self.viewport.render_grid(self.pose_data(state) for state in samples)):
                tile.image = image
                tile.update()
            self.grid_frames_shown += 1
        else:
            self.viewport.render(self.twin.data)
        self.frames_shown += 1

    def pose_data(self, frame: dict) -> mj.MjData:
        self.set_pose(frame)
        return self.twin.data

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
        for name, position in joints.items():
            if name in self.by_name and name not in twin.names:
                data.qpos[self.by_name[name]] = position
        mj.mj_fwdPosition(twin.model, data)
        return angles

    def finish(self) -> None:
        if self.last_step:
            scope = "vista insieme" if not self.grid.isHidden() else f"ambiente {self.last_environment}"
            self.caption.setText(f"Ultima posa ricevuta · {scope} · passo PPO {self.last_step}")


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
