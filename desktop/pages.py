"""Functional sensor, training and reference panels."""

from codecs import getincrementaldecoder
import json
import os
from pathlib import Path, PurePosixPath
import re
from time import time_ns

import mujoco as mj
import numpy as np
from PySide6.QtCore import QProcess, QProcessEnvironment, QSignalBlocker, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QComboBox, QFormLayout, QHBoxLayout, QLabel, QPlainTextEdit, QProgressBar, QScrollArea, QSpinBox,
    QTextBrowser, QVBoxLayout, QWidget,
)

from desktop.training_view import CheckpointPlayback, TrainingChart, TrainingView
from desktop.viewport import close_render_context, image_from_rgb
from desktop.widgets import DepthGrid, button, card, label
from desktop.workspace import python_command
from models.paths import RUNS
from models.sources import ROOT
from simulation.upstream import runtime
from training.progress import TrainingProgress


VELSTAND_TASK = "Mjlab-VelStand-Flat-Backlash-MicroDuck"
ISAAC_TASK = "IsaacContrib-Velocity-Flat-MicroDuck"
ISAAC_CHECKOUT = "isaaclab-467b345"


class Sensors(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.camera = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.view, camera_layout = card("Camera simulata")
        self.image = QLabel()
        self.image.setMinimumSize(320, 240)
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        camera_layout.addWidget(self.image, 1)
        right, depth_layout = card("LiDAR ToF · 8 × 8 · mm")
        self.depth = DepthGrid()
        depth_layout.addWidget(self.depth)
        row.addWidget(self.view, 2)
        row.addWidget(right, 1)
        layout.addLayout(row, 1)
        imu, imu_layout = card("IMU del tronco e della testa")
        self.imu = label("", "muted")
        imu_layout.addWidget(self.imu)
        layout.addWidget(imu)
        self.frame_key = None

    def detach(self):
        if self.camera is not None:
            # The upstream Camera applies its mount correction in-place exactly once.
            close_render_context(self.camera.renderer)
            self.camera = None
        self.frame_key = None

    def refresh(self, twin) -> None:
        key = (twin.tick_count, self.width(), self.height())
        if key == self.frame_key:
            return
        rendered = image_from_rgb(self.capture(twin))
        self.frame_key = key
        target = self.image.size().boundedTo(self.view.size())
        self.image.setPixmap(QPixmap.fromImage(rendered).scaled(
            target, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation,
        ))
        self.depth.show_zones(*twin.tof.frame(twin.data))
        imu = twin.imu()
        values = []
        for key, name in (("trunk", "Tronco"), ("head", "Testa")):
            gyro = "  ".join(f"{n:+.3f}" for n in imu[key]["gyro_rad_s"])
            accel = "  ".join(f"{n:+.3f}" for n in imu[key]["acceleration_m_s2"])
            values.append(f"{name}    giroscopio {gyro} rad/s     accelerometro {accel} m/s²")
        self.imu.setText("\n".join(values))

    def capture(self, twin) -> np.ndarray:
        """One upstream camera mount and RGB orientation shared by Sensors and AI."""
        if self.camera is None:
            self.camera = runtime()[1].Camera(twin.model, "head_camera")
            mj.mj_forward(twin.model, twin.data)
        self.camera.renderer.update_scene(twin.data, camera=self.camera.camera)
        # robotd's consumer rotates the same raw sensor image 90 degrees clockwise.
        return np.ascontiguousarray(np.rot90(self.camera.renderer.render(), k=-1))


class Training(QWidget):
    def __init__(self, preview_policy, open_results) -> None:
        super().__init__()
        self.preview_policy = preview_policy
        self.open_results = open_results
        self.preview_path: Path | None = None
        self.export_path: Path | None = None
        self.last_checkpoint: Path | None = None
        self.first_checkpoint: Path | None = None
        self.checkpoint_task: str | None = None
        self.requested_envs = 0
        self.requested_iterations = 0
        self.quick_check = False
        self.evaluate_after = False
        self.automatic_comparison = False
        self.stop_file: Path | None = None
        self.comparison: tuple[Path, Path, Path] | None = None
        self.progress = TrainingProgress()
        self.job_log: Path | None = None
        self.run_report: Path | None = None
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardOutput.connect(self.read)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.error)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        arena, arena_layout = card("Ambiente di addestramento")
        self.environment_choice = QComboBox()
        self.environment_choice.setAccessibleName("Ambiente CUDA osservato")
        self.environment_choice.setMaximumWidth(260)
        self.environment_choice.currentIndexChanged.connect(self.change_environment)
        self.environment_choice.hide()
        arena_layout.addWidget(self.environment_choice)
        self.live_view = TrainingView(parallel=True)
        arena_layout.addWidget(self.live_view, 1)
        self.chart = TrainingChart()
        arena_layout.addWidget(self.chart)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(1000)
        self.log.setMaximumHeight(176)
        self.log.hide()
        arena_layout.addWidget(self.log)
        layout.addWidget(arena, 3)

        controls = QScrollArea()
        controls.setWidgetResizable(True)
        controls.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        controls.setMinimumWidth(335)
        side = QWidget()
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(0, 0, 2, 0)
        options, option_layout = card("Avvia una sessione")
        self.tasks = QComboBox()
        for caption, task in (
            ("Affina camminata ed equilibrio · Pollen", VELSTAND_TASK),
            ("Camminata su piano · Isaac Lab e Newton", ISAAC_TASK),
            ("Camminata su piano", "Mjlab-Velocity-Flat-MicroDuck"),
            ("Rialzata", "Mjlab-StandUp-Flat-MicroDuck"),
            ("Seduta e rialzata", "Mjlab-SitStand-Flat-MicroDuck"),
            ("Presa a terra", "Mjlab-GroundPick-Flat-MicroDuck"),
        ):
            self.tasks.addItem(caption, task)
        self.tasks.setAccessibleName("Obiettivo della sessione")
        option_layout.addWidget(self.tasks)
        self.profile_hint = label("", "muted")
        self.profile_hint.setWordWrap(True)
        option_layout.addWidget(self.profile_hint)
        self.envs = QSpinBox()
        self.envs.setRange(8, 1024)
        self.envs.setValue(32)
        self.iterations = QSpinBox()
        self.iterations.setRange(1, 20000)
        self.iterations.setValue(45)
        self.advanced = QWidget()
        self.advanced.setObjectName("transparent")
        advanced_layout = QVBoxLayout(self.advanced)
        advanced_layout.setContentsMargins(0, 5, 0, 0)
        settings = QFormLayout()
        settings.addRow("Ambienti CUDA", self.envs)
        settings.addRow("Iterazioni", self.iterations)
        advanced_layout.addLayout(settings)
        self.pollen_start = QCheckBox("Parti dalla camminata Pollen")
        self.pollen_start.setChecked(True)
        self.pollen_start.setToolTip("Carica i pesi di camminata Pollen. Isaac Lab usa aggiornamenti più piccoli.")
        advanced_layout.addWidget(self.pollen_start)
        self.start_button = button("Avvia addestramento", self.start, primary=True)
        option_layout.addWidget(self.start_button)
        self.auto_compare = QCheckBox("Valuta al termine")
        self.auto_compare.setChecked(True)
        option_layout.addWidget(self.auto_compare)
        self.smoke_button = button("Verifica la GPU", self.start_smoke)
        option_layout.addWidget(self.smoke_button)
        advanced_button = button("Opzioni e checkpoint", self.advanced.setVisible)
        advanced_button.setCheckable(True)
        option_layout.addWidget(advanced_button)
        option_layout.addWidget(self.advanced)
        self.advanced.hide()
        self.resume_button = button("Riprendi checkpoint", lambda: self.choose_checkpoint("resume"))
        self.export_button = button("Esporta ONNX", lambda: self.choose_checkpoint("export"))
        self.export_last_button = button("Esporta ultimo checkpoint", self.export_last)
        self.export_last_button.setEnabled(False)
        self.evaluate_button = button("Valuta ONNX VelStand", self.choose_onnx)
        self.evaluate_last_button = button("Valuta ultimo ONNX", self.evaluate_last)
        self.evaluate_last_button.setEnabled(False)
        self.preview_button = button("Prova nel gemello", self.preview_candidate)
        self.preview_button.setEnabled(False)
        self.restore_button = button("Usa rete Pollen", lambda: self.preview_policy(None))
        for action in (self.resume_button, self.export_button, self.export_last_button, self.evaluate_button,
                       self.evaluate_last_button, self.preview_button, self.restore_button):
            advanced_layout.addWidget(action)
        advanced_layout.addWidget(button("Apri log e checkpoint", self.open_runs))
        side_layout.addWidget(options)

        progress, progress_layout = card("Stato della sessione")
        self.status = label("Pronto a iniziare. Verifica la GPU esegue tre iterazioni.", "muted")
        self.status.setWordWrap(True)
        progress_layout.addWidget(self.status)
        self.compare_button = button("Confronta i checkpoint", lambda: self.compare_checkpoints())
        self.compare_button.setEnabled(False)
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        progress_layout.addWidget(self.progress_bar)
        self.progress_summary = label("", "muted")
        self.progress_summary.setWordWrap(True)
        progress_layout.addWidget(self.progress_summary)
        self.stop_button = button("Ferma al prossimo checkpoint", self.request_stop)
        self.stop_button.hide()
        progress_layout.addWidget(self.stop_button)
        progress_layout.addWidget(self.compare_button)
        progress_layout.addWidget(button("Apri i risultati", lambda: self.open_results()))
        log_button = button("Mostra log", self.log.setVisible)
        log_button.setCheckable(True)
        progress_layout.addWidget(log_button)
        side_layout.addWidget(progress)
        side_layout.addStretch(1)
        controls.setWidget(side)
        layout.addWidget(controls, 1)
        self.distro = os.environ.get("MICRODUCK_WSL_DISTRO", "Microduck-Ubuntu")
        self.tasks.currentIndexChanged.connect(self.update_weight_option)
        self.envs.valueChanged.connect(self.show_profile)
        self.iterations.valueChanged.connect(self.show_profile)
        self.pollen_start.toggled.connect(self.show_profile)
        self.show_profile()

    def show_profile(self) -> None:
        from_pollen = self.tasks.currentData() in {VELSTAND_TASK, ISAAC_TASK} and self.pollen_start.isChecked()
        weights = " · checkpoint Pollen" if from_pollen else ""
        self.profile_hint.setText(f"{self.envs.value()} ambienti · {self.iterations.value()} iterazioni{weights}")

    def start(self) -> None:
        self.train(automatic=self.auto_compare.isEnabled() and self.auto_compare.isChecked())

    def start_smoke(self) -> None:
        self.quick_check = True
        self.evaluate_after = False
        self.requested_envs = 32
        self.requested_iterations = 3
        self.launch("smoke", [], "PPO", task=VELSTAND_TASK)

    def train(self, checkpoint: Path | None = None, *, automatic: bool = False) -> None:
        self.quick_check = False
        self.evaluate_after = automatic
        self.requested_envs = self.envs.value()
        self.requested_iterations = self.iterations.value()
        task = self.tasks.currentData()
        count, iterations = str(self.requested_envs), str(self.requested_iterations)
        if task == ISAAC_TASK:
            args = ["--num_envs", count, "--max_iterations", iterations, "--seed", "42", "--run_name", "studio",
                    "agent.save_interval=20"]
            if checkpoint is not None:
                args += ["--checkpoint", self.linux_checkpoint(checkpoint, task)]
            mode = "warm" if checkpoint is None and self.pollen_start.isChecked() else "train"
            self.launch(mode, args, "PPO", task=task)
            return
        short_run = self.iterations.value() <= 3
        mode = "smoke" if short_run else "train"
        arguments = ["--env.scene.num-envs", count, "--agent.max-iterations", iterations,
                     "--agent.seed", "42", "--env.seed", "42"]
        if checkpoint is None and task == VELSTAND_TASK and self.pollen_start.isChecked():
            mode = "warm"
        if checkpoint is not None:
            path = self.linux_checkpoint(checkpoint)
            run = Path(path).parent.name
            arguments += ["--agent.resume", "True", "--agent.load-run", f"^{re.escape(run)}$",
                          "--agent.load-checkpoint", Path(path).name, "--agent.run-name", "studio_resume"]
        if mode != "smoke":
            arguments += ["--agent.save-interval", "20"]
        self.launch(mode, arguments, "PPO")

    def linux_checkpoint(self, checkpoint: Path, task: str | None = None) -> str:
        name = checkpoint.as_posix()
        share = f"//wsl.localhost/{self.distro}"
        prefix = self.runs(task).as_posix() + "/"
        if not name.casefold().startswith(prefix.casefold()) or checkpoint.suffix != ".pt" or not checkpoint.is_file():
            raise ValueError(f"Scegli un checkpoint .pt nelle sessioni WSL di {self.distro}.")
        return name[len(share):]

    def choose_checkpoint(self, action: str) -> None:
        selected, _ = QFileDialog.getOpenFileName(self, "Scegli checkpoint",
                                                  str(self.runs()), "Checkpoint di addestramento (*.pt)")
        if selected:
            try:
                checkpoint = Path(selected)
                if action == "resume":
                    self.train(checkpoint, automatic=self.auto_compare.isEnabled() and self.auto_compare.isChecked())
                else:
                    self.export_checkpoint(checkpoint)
            except ValueError as exc:
                self.status.setText(str(exc))

    def export_checkpoint(self, checkpoint: Path, task: str | None = None) -> None:
        task = task or self.tasks.currentData()
        linux_checkpoint = self.linux_checkpoint(checkpoint, task)
        self.export_path = RUNS / "trained" / f"{checkpoint.stem}-{time_ns()}.onnx"
        self.export_path.parent.mkdir(parents=True, exist_ok=True)
        linux_output = self.windows_path_in_wsl(self.export_path)
        flags = [linux_checkpoint, linux_output] if task == ISAAC_TASK else [
            "--checkpoint-file", linux_checkpoint, "--onnx-file", linux_output,
        ]
        self.launch("export", flags, "Esportazione ONNX", task=task)

    def export_last(self) -> None:
        if self.last_checkpoint is not None:
            try:
                self.export_checkpoint(self.last_checkpoint, task=self.checkpoint_task)
            except (OSError, ValueError) as exc:
                self.status.setText(str(exc))

    def find_checkpoints(self) -> list[Path]:
        run = PurePosixPath(self.progress.run_directory)
        if run.parts[:2] != ("logs", "rsl_rl") or ".." in run.parts:
            return []
        folder = self.runs(self.checkpoint_task).joinpath(*run.parts[2:])
        candidates = [p for p in folder.glob("model_*.pt") if p.stem.removeprefix("model_").isdecimal()]
        candidates.sort(key=lambda p: int(p.stem.removeprefix("model_")))
        reference = folder / "reference.pt"
        if candidates and self.checkpoint_task == ISAAC_TASK and reference.is_file():
            candidates.insert(0, reference)
        return candidates

    def compare_checkpoints(self, *, automatic: bool = False) -> None:
        if self.first_checkpoint is None or self.last_checkpoint is None:
            return
        try:
            engine = "newton" if self.checkpoint_task == ISAAC_TASK else "pollen"
            folder = RUNS / "policy-evaluation" / f"{engine}-{self.last_checkpoint.parent.name}-{time_ns()}"
            folder.mkdir(parents=True, exist_ok=True)
            first, final = folder / "primo.onnx", folder / "ultimo.onnx"
            self.comparison = first, final, folder / "result.json"
            self.automatic_comparison = automatic
            paths = [self.linux_checkpoint(self.first_checkpoint, self.checkpoint_task), self.windows_path_in_wsl(first),
                     self.linux_checkpoint(self.last_checkpoint, self.checkpoint_task), self.windows_path_in_wsl(final)]
            self.launch("export-pair", paths, "Esportazione confronto", task=self.checkpoint_task)
        except (OSError, ValueError) as exc:
            self.status.setText(str(exc))

    def open_comparison(self, path: Path) -> bool:
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
            playback = CheckpointPlayback(report, self)
        except (OSError, KeyError, TypeError, ValueError) as exc:
            self.status.setText(f"Confronto non visualizzabile. {exc}")
            return False
        self.comparison_popup = playback
        playback.open()
        return True

    @staticmethod
    def windows_path_in_wsl(path: Path) -> str:
        text = path.resolve().as_posix()
        if not path.drive or text[1:3] != ":/":
            raise ValueError("Il progetto deve essere su un'unità locale Windows.")
        return f"/mnt/{text[0].lower()}{text[2:]}"

    def choose_onnx(self) -> None:
        folder = RUNS / "trained"
        selected, _ = QFileDialog.getOpenFileName(self, "Scegli rete VelStand", str(self.export_path or folder),
                                                  "Policy ONNX (*.onnx)")
        if selected:
            self.evaluate_onnx(Path(selected))

    def evaluate_last(self) -> None:
        if self.export_path is not None and self.export_path.is_file():
            self.evaluate_onnx(self.export_path)

    def evaluate_onnx(self, path: Path) -> None:
        if self.process.state() != QProcess.ProcessState.NotRunning:
            return
        self.preview_path = path.resolve()
        console, arguments = python_command("-m", "training.evaluate_onnx", str(self.preview_path))
        self.start_job(console, arguments, "Valutazione ONNX")

    def preview_candidate(self) -> None:
        if self.preview_path is not None:
            self.preview_policy(self.preview_path)

    def launch(self, mode: str, arguments: list[str], operation: str, *, task: str | None = None) -> None:
        if self.process.state() != QProcess.ProcessState.NotRunning:
            return
        wsl_path = self.windows_path_in_wsl(ROOT)
        task = task or self.tasks.currentData()
        environment = ["PYTHONDONTWRITEBYTECODE=1"]
        if operation == "PPO":
            self.checkpoint_task = task
            self.stop_file = RUNS / "training-ui" / f"stop-{time_ns()}"
            environment.append(f"MICRODUCK_STOP_FILE={self.windows_path_in_wsl(self.stop_file)}")
        if task == ISAAC_TASK:
            command = ["bash", "training/isaaclab.sh", mode, "flat"]
        else:
            environment.extend([f"MICRODUCK_TASK={task}", "MICRODUCK_LIVE=1"])
            command = ["bash", "training/mjlab.sh", mode]
        self.start_job("wsl.exe", [
            "-d", self.distro, "-u", "ducklab", "--cd", wsl_path, "--exec", "env", *environment, *command, *arguments,
        ], operation)

    def request_stop(self) -> None:
        if self.stop_file is None or self.process.state() == QProcess.ProcessState.NotRunning:
            return
        try:
            self.stop_file.touch()
        except OSError as exc:
            self.status.setText(f"Impossibile richiedere l'arresto. {exc}")
            return
        self.stop_button.setEnabled(False)
        self.status.setText("Arresto richiesto. Salvataggio al prossimo checkpoint.")

    def start_job(self, program: str, arguments: list[str], operation: str) -> None:
        if self.process.state() != QProcess.ProcessState.NotRunning:
            return
        self.log.clear()
        self.operation = operation
        self.job_log = RUNS / "training-ui" / f"session-{time_ns()}.log"
        self.job_log.parent.mkdir(parents=True, exist_ok=True)
        self.console_decoder = getincrementaldecoder("utf-8")(errors="replace")
        if operation == "PPO":
            self.last_checkpoint = None
            self.first_checkpoint = None
            self.run_report = None
            self.progress = TrainingProgress()
            self.progress_bar.setVisible(True)
            self.progress_bar.setRange(0, 0)
            self.progress_summary.setText("Avvio mjlab tramite WSL2")
            self.chart.set_iterations([])
            self.chart.metric.setCurrentIndex(0)
            self.live_view.reset()
            self.environment_choice.hide()
            with QSignalBlocker(self.environment_choice):
                self.environment_choice.clear()
        self.enable_actions(False)
        self.stop_button.setEnabled(operation == "PPO")
        self.stop_button.setVisible(operation == "PPO")
        if operation == "PPO":
            self.status.setText("Verifica GPU in corso" if self.quick_check else "Addestramento in corso")
        else:
            self.status.setText(f"{operation} in corso")
        self.process.setProgram(program)
        self.process.setWorkingDirectory(str(ROOT))
        environment = QProcessEnvironment.systemEnvironment()
        environment.insert("WSL_UTF8", "1")
        self.process.setProcessEnvironment(environment)
        self.process.setArguments(arguments)
        self.process.start()

    def read(self, *, finished: bool = False) -> None:
        value = self.console_decoder.decode(bytes(self.process.readAllStandardOutput()), final=finished)
        if self.job_log is not None and value:
            try:
                with self.job_log.open("a", encoding="utf-8") as handle:
                    handle.write(value)
            except OSError as exc:
                self.status.setToolTip(f"Log su disco non disponibile. {exc}")
        if self.operation == "PPO":
            waiting_for_pose = self.progress.frames_received == 0
            value = self.progress.consume(value, finished=finished)
            if self.progress.frame is not None:
                self.present_training_pose()
            if value or finished or (waiting_for_pose and self.progress.frames_received):
                self.show_progress()
        if value:
            self.log.moveCursor(QTextCursor.MoveOperation.End)
            self.log.insertPlainText(value)

    def change_environment(self) -> None:
        self.live_view.reset()
        self.present_training_pose()
        if self.process.state() == QProcess.ProcessState.NotRunning:
            self.live_view.finish()

    def present_training_pose(self) -> None:
        frame = self.progress.frame
        if frame is None:
            return
        samples = frame.get("samples", [])
        together = False
        if samples:
            if self.environment_choice.count() != len(samples) + 1:
                with QSignalBlocker(self.environment_choice):
                    self.environment_choice.clear()
                    self.environment_choice.addItem(f"Mostra insieme · {len(samples)} ambienti", -1)
                    for i in range(len(samples)):
                        self.environment_choice.addItem(f"Ambiente {i + 1}", i)
                self.environment_choice.show()
            choice = self.environment_choice.currentData()
            together = choice == -1
            selected = max(0, choice)
            frame = {**frame, **samples[selected], "environment": selected + 1}
        try:
            self.live_view.present(frame, together=together)
        except (KeyError, RuntimeError, TypeError, ValueError) as exc:
            self.live_view.caption.setText(str(exc))

    def show_progress(self) -> None:
        metrics = self.progress.iterations
        if not metrics:
            if self.progress.gpu:
                stage = "raccolta esperienze" if self.progress.frames_received else "inizializzazione degli ambienti"
                self.progress_summary.setText(f"{self.progress.gpu} · {stage}")
            return
        self.progress_bar.setRange(0, self.requested_iterations)
        self.progress_bar.setValue(len(metrics))
        self.progress_bar.setFormat("%v / %m iterazioni")
        last = next(reversed(metrics.values()))
        details = [self.progress.gpu, f"{self.requested_envs} ambienti"]
        if "steps" in last:
            details.append(f"{last['steps']} passi")
        if "steps_per_second" in last:
            details.append(f"{last['steps_per_second']} passi/s")
        if "reward" in last:
            details.append(f"ricompensa {last['reward']:.2f}")
        if "eta" in last:
            details.append(f"stima residua {last['eta']}")
        self.progress_summary.setText(" · ".join(part for part in details if part))
        rewards = [(iteration + 1, row["reward"]) for iteration, row in metrics.items() if "reward" in row]
        if rewards:
            change = rewards[-1][1] - rewards[0][1]
            if len(rewards) > 1:
                self.progress_summary.setText(self.progress_summary.text() + f" ({change:+.2f} dal primo dato)")
        self.chart.set_iterations(list(metrics.values()))

    def archive_session(self, ok: bool) -> None:
        if self.job_log is None or not self.progress.iterations:
            return
        session = {
            "task": self.checkpoint_task, "gpu": self.progress.gpu, "environments": self.requested_envs,
            "state": "stopped" if self.progress.stopped_checkpoint else "completed" if ok else "error",
            "stopped_checkpoint": self.progress.stopped_checkpoint,
            "iterations": list(self.progress.iterations.values()),
            "run_directory": self.progress.run_directory,
        }
        archive = self.job_log.with_suffix(".json")
        try:
            archive.write_text(json.dumps(session, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        except OSError as exc:
            self.status.setToolTip(f"Cronologia della sessione non salvata. {exc}")
        else:
            self.run_report = archive

    def finished(self, status, reason) -> None:
        self.read(finished=True)
        self.stop_button.setEnabled(False)
        self.stop_button.hide()
        ok = status == 0 and reason == QProcess.ExitStatus.NormalExit
        if self.operation == "PPO":
            saved = self.find_checkpoints() if ok else []
            self.first_checkpoint = saved[0] if saved else None
            self.last_checkpoint = saved[-1] if saved else None
            self.progress_bar.setVisible(bool(self.progress.iterations))
            self.live_view.finish()
            self.archive_session(ok)
        if self.operation == "Valutazione ONNX" and not ok:
            self.preview_path = None
        self.enable_actions(True)
        if (ok and self.operation == "PPO" and self.evaluate_after and not self.progress.stopped_checkpoint
                and self.compare_button.isEnabled()):
            self.compare_checkpoints(automatic=True)
            return
        if ok and self.operation == "Esportazione confronto" and self.comparison is not None:
            first, final, report = self.comparison
            if not (first.is_file() and final.is_file()):
                self.status.setText("L'esportatore non ha prodotto entrambe le reti.")
                return
            console, flags = python_command("-m", "training.evaluate_onnx", str(final), "--baseline", str(first),
                                            "--out", str(report))
            if self.requested_iterations > 3:
                flags.append("--robust")
            self.start_job(console, flags, "Confronto checkpoint")
            return
        if ok and self.operation == "Confronto checkpoint" and self.comparison is not None:
            report = self.comparison[2]
            if self.run_report is not None and report.is_file():
                try:
                    report.with_name("session.json").write_bytes(self.run_report.read_bytes())
                except OSError as exc:
                    self.status.setToolTip(f"Cronologia del confronto non salvata. {exc}")
            if self.automatic_comparison:
                self.status.setText("Valutazione salvata" if report.is_file() else "Il rapporto non è stato salvato.")
                if report.is_file() and self.isVisible():
                    self.open_results(report)
            elif self.open_comparison(report):
                self.status.setText("Confronto checkpoint completato")
            self.status.setToolTip(str(report))
            return
        if ok and self.operation == "Esportazione ONNX" and not (self.export_path and self.export_path.is_file()):
            self.status.setText("L'esportatore si è chiuso senza salvare il file ONNX.")
            return
        if self.operation == "PPO":
            success = "Verifica GPU completata" if self.quick_check else "Addestramento completato"
            if self.last_checkpoint is None:
                success = "La sessione si è chiusa senza salvare un checkpoint."
            elif self.progress.stopped_checkpoint:
                success = f"Sessione interrotta. Salvato {self.last_checkpoint.name}."
        else:
            success = f"{self.operation} completata"
        result = success if ok else f"{self.operation} terminata con codice {status}"
        self.status.setText(result)
        self.status.setToolTip(str(self.job_log) if self.job_log is not None else "")
        if self.last_checkpoint is not None and self.operation == "PPO":
            self.progress_summary.setText(self.progress_summary.text() + f" · {self.last_checkpoint.name} salvato")

    def error(self, _error) -> None:
        self.stop_button.setEnabled(False)
        self.stop_button.hide()
        if self.operation == "Valutazione ONNX":
            self.preview_path = None
        if self.operation == "PPO":
            self.progress_bar.setVisible(False)
        self.enable_actions(True)
        self.status.setText(self.process.errorString())

    def enable_actions(self, enabled: bool) -> None:
        for item in (self.start_button, self.smoke_button, self.resume_button, self.export_button, self.tasks,
                     self.envs, self.iterations, self.evaluate_button, self.restore_button):
            item.setEnabled(enabled)
        self.preview_button.setEnabled(enabled and self.preview_path is not None)
        self.evaluate_last_button.setEnabled(enabled and self.export_path is not None and self.export_path.is_file())
        self.export_last_button.setEnabled(enabled and self.last_checkpoint is not None)
        self.compare_button.setEnabled(enabled and self.first_checkpoint is not None and
                                       self.first_checkpoint != self.last_checkpoint and
                                       self.checkpoint_task in {VELSTAND_TASK, ISAAC_TASK})
        self.update_weight_option()

    def update_weight_option(self) -> None:
        can_configure = self.start_button.isEnabled() and self.tasks.currentData() in {VELSTAND_TASK, ISAAC_TASK}
        self.pollen_start.setEnabled(can_configure)
        self.auto_compare.setEnabled(can_configure)
        self.show_profile()

    def runs(self, task: str | None = None) -> Path:
        task = task or self.tasks.currentData()
        checkout = ISAAC_CHECKOUT if task == ISAAC_TASK else "microduck_rl"
        return Path(f"//wsl.localhost/{self.distro}/opt/microduck/{checkout}/logs/rsl_rl")

    def open_runs(self) -> None:
        path = self.runs()
        if path.is_dir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        else:
            self.status.setText("La cartella delle sessioni apparirà dopo il primo avvio mjlab.")


class References(QTextBrowser):
    def __init__(self) -> None:
        super().__init__()
        self.setOpenExternalLinks(True)

    def show_file(self, path: str) -> None:
        document = ROOT / path
        self.document().setBaseUrl(QUrl.fromLocalFile(str(document)))
        self.setMarkdown(document.read_text(encoding="utf-8"))
