"""Functional sensor, training and reference panels."""

from codecs import getincrementaldecoder
import json
import os
from pathlib import Path, PurePosixPath
import re
from time import time_ns

import mujoco as mj
import numpy as np
from PySide6.QtCore import QProcess, QProcessEnvironment, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QComboBox, QHBoxLayout, QLabel, QPlainTextEdit, QProgressBar, QSpinBox,
    QTextBrowser, QVBoxLayout, QWidget,
)

from desktop.training_view import CheckpointPlayback, TrainingView
from desktop.viewport import image_from_rgb
from desktop.widgets import DepthGrid, Plot, button, card, label
from desktop.workspace import python_command
from models.sources import ROOT
from simulation.upstream import runtime
from training.progress import TrainingProgress


VELSTAND_TASK = "Mjlab-VelStand-Flat-Backlash-MicroDuck"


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
            self.camera.renderer.close()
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
    def __init__(self, preview_policy) -> None:
        super().__init__()
        self.preview_policy = preview_policy
        self.preview_path: Path | None = None
        self.export_path: Path | None = None
        self.last_checkpoint: Path | None = None
        self.first_checkpoint: Path | None = None
        self.checkpoint_task: str | None = None
        self.comparison: tuple[Path, Path, Path] | None = None
        self.progress = TrainingProgress()
        self.job_log: Path | None = None
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardOutput.connect(self.read)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.error)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        heading = label("Scegli un obiettivo, addestra sulla RTX e prova il tuo ONNX nel gemello.")
        heading.setWordWrap(True)
        layout.addWidget(heading)
        options, option_layout = card("Configurazione sessione")
        settings = QHBoxLayout()
        self.tasks = QComboBox()
        for caption, task in (
            ("VelStand con backlash", VELSTAND_TASK),
            ("Camminata", "Mjlab-Velocity-Flat-MicroDuck"),
            ("Rialzata", "Mjlab-StandUp-Flat-MicroDuck"),
            ("Seduta e rialzata", "Mjlab-SitStand-Flat-MicroDuck"),
            ("Presa a terra", "Mjlab-GroundPick-Flat-MicroDuck"),
        ):
            self.tasks.addItem(caption, task)
        self.envs = QSpinBox()
        self.envs.setRange(8, 1024)
        self.envs.setValue(32)
        self.iterations = QSpinBox()
        self.iterations.setRange(1, 20000)
        self.iterations.setValue(120)
        for caption, field in (("Task", self.tasks), ("Ambienti CUDA", self.envs), ("Iterazioni", self.iterations)):
            settings.addWidget(label(caption, "muted"))
            settings.addWidget(field, int(field is self.tasks))
            field.setAccessibleName(caption)
        option_layout.addLayout(settings)
        self.pollen_start = QCheckBox("Parti dalla camminata Pollen")
        self.pollen_start.setChecked(True)
        self.pollen_start.setToolTip("Carica il checkpoint Pollen pubblicato e avvia un nuovo ciclo PPO VelStand.")
        option_layout.addWidget(self.pollen_start)
        layout.addWidget(options)
        command = QHBoxLayout()
        self.start_button = button("Avvia addestramento", self.start, primary=True)
        command.addWidget(self.start_button)
        self.smoke_button = button("Prova rapida", self.start_smoke)
        command.addWidget(self.smoke_button)
        self.resume_button = button("Riprendi checkpoint", lambda: self.choose_checkpoint("resume"))
        self.export_button = button("Esporta ONNX", lambda: self.choose_checkpoint("export"))
        command.addWidget(self.resume_button)
        command.addWidget(self.export_button)
        command.addWidget(button("Apri log e checkpoint", self.open_runs))
        command.addStretch()
        self.status = label("La prova rapida verifica CUDA con 32 ambienti e 3 iterazioni.", "muted")
        self.status.setWordWrap(True)
        layout.addLayout(command)
        evaluation = QHBoxLayout()
        self.export_last_button = button("Esporta ultimo checkpoint", self.export_last)
        evaluation.addWidget(self.export_last_button)
        self.export_last_button.setEnabled(False)
        self.evaluate_button = button("Valuta ONNX VelStand", self.choose_onnx)
        evaluation.addWidget(self.evaluate_button)
        self.evaluate_last_button = button("Valuta ultimo ONNX", self.evaluate_last)
        self.evaluate_last_button.setEnabled(False)
        evaluation.addWidget(self.evaluate_last_button)
        self.preview_button = button("Prova nel gemello", self.preview_candidate)
        self.preview_button.setEnabled(False)
        evaluation.addWidget(self.preview_button)
        self.restore_button = button("Usa rete Pollen", lambda: self.preview_policy(None))
        evaluation.addWidget(self.restore_button)
        evaluation.addStretch()
        layout.addLayout(evaluation)
        compare = QHBoxLayout()
        self.compare_button = button("Confronta primo e ultimo checkpoint", self.compare_checkpoints, primary=True)
        self.compare_button.setEnabled(False)
        compare.addWidget(self.compare_button)
        self.open_comparison_button = button("Apri un confronto salvato", self.choose_comparison)
        compare.addWidget(self.open_comparison_button)
        compare.addStretch()
        layout.addLayout(compare)
        layout.addWidget(self.status)
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        self.progress_summary = label("", "muted")
        self.progress_summary.setWordWrap(True)
        layout.addWidget(self.progress_summary)
        self.reward_plot = Plot("Ricompensa media per episodio", "", "#77dbcc", (-1.0, 0.0),
                                time_unit="iter.", span=20)
        self.reward_plot.setVisible(False)
        self.live_view = TrainingView()
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(1000)
        body = QHBoxLayout()
        body.addWidget(self.live_view, 5)
        monitoring = QVBoxLayout()
        monitoring.addWidget(self.reward_plot)
        monitoring.addWidget(self.log, 1)
        body.addLayout(monitoring, 4)
        layout.addLayout(body, 1)
        self.distro = os.environ.get("MICRODUCK_WSL_DISTRO", "Microduck-Ubuntu")
        self.tasks.currentIndexChanged.connect(self.update_weight_option)

    def start(self) -> None:
        self.train()

    def start_smoke(self) -> None:
        self.tasks.setCurrentIndex(0)
        self.envs.setValue(32)
        self.iterations.setValue(3)
        self.train(smoke=True)

    def train(self, checkpoint: Path | None = None, *, smoke: bool = False) -> None:
        short_run = self.iterations.value() <= 3
        mode = "smoke" if short_run else "train"
        count, steps = str(self.envs.value()), str(self.iterations.value())
        arguments = ["--env.scene.num-envs", count, "--agent.max-iterations", steps]
        if not smoke and checkpoint is None and self.tasks.currentData() == VELSTAND_TASK and self.pollen_start.isChecked():
            mode = "warm"
        if checkpoint is not None:
            path = self.linux_checkpoint(checkpoint)
            run = Path(path).parent.name
            arguments += ["--agent.resume", "True", "--agent.load-run", f"^{re.escape(run)}$",
                          "--agent.load-checkpoint", Path(path).name, "--agent.run-name", "studio_resume"]
        self.launch(mode, arguments, "PPO")

    def linux_checkpoint(self, checkpoint: Path) -> str:
        name = checkpoint.as_posix()
        share = f"//wsl.localhost/{self.distro}"
        prefix = share + "/opt/microduck/microduck_rl/logs/rsl_rl/"
        if not name.casefold().startswith(prefix.casefold()) or checkpoint.suffix != ".pt" or not checkpoint.is_file():
            raise ValueError(f"Scegli un checkpoint .pt nelle sessioni WSL di {self.distro}.")
        return name[len(share):]

    def choose_checkpoint(self, action: str) -> None:
        selected, _ = QFileDialog.getOpenFileName(self, "Scegli checkpoint",
                                                  str(self.runs()), "Checkpoint mjlab (*.pt)")
        if selected:
            try:
                checkpoint = Path(selected)
                if action == "resume":
                    self.train(checkpoint)
                else:
                    self.export_checkpoint(checkpoint)
            except ValueError as exc:
                self.status.setText(str(exc))

    def export_checkpoint(self, checkpoint: Path, task: str | None = None) -> None:
        linux_checkpoint = self.linux_checkpoint(checkpoint)
        self.export_path = ROOT / "runs" / "trained" / f"{checkpoint.stem}-{time_ns()}.onnx"
        self.export_path.parent.mkdir(parents=True, exist_ok=True)
        linux_output = self.windows_path_in_wsl(self.export_path)
        self.launch("export", ["--checkpoint-file", linux_checkpoint, "--onnx-file", linux_output],
                    "Esportazione ONNX", task=task)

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
        folder = self.runs().joinpath(*run.parts[2:])
        candidates = [p for p in folder.glob("model_*.pt") if p.stem.removeprefix("model_").isdecimal()]
        return sorted(candidates, key=lambda p: int(p.stem.removeprefix("model_")))

    def compare_checkpoints(self) -> None:
        if self.first_checkpoint is None or self.last_checkpoint is None:
            return
        try:
            folder = ROOT / "runs" / "policy-evaluation" / f"checkpoints-{time_ns()}"
            folder.mkdir(parents=True, exist_ok=True)
            first, final = folder / "primo.onnx", folder / "ultimo.onnx"
            self.comparison = first, final, folder / "result.json"
            paths = [self.linux_checkpoint(self.first_checkpoint), self.windows_path_in_wsl(first),
                     self.linux_checkpoint(self.last_checkpoint), self.windows_path_in_wsl(final)]
            self.launch("export-pair", paths, "Esportazione confronto", task=self.checkpoint_task)
        except (OSError, ValueError) as exc:
            self.status.setText(str(exc))

    def choose_comparison(self) -> None:
        folder = ROOT / "runs" / "policy-evaluation"
        selected, _ = QFileDialog.getOpenFileName(self, "Apri confronto tra checkpoint", str(folder),
                                                  "Rapporto di confronto (*.json)")
        if selected:
            self.open_comparison(Path(selected))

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
        folder = ROOT / "runs" / "trained"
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
        wsl_path = self.windows_path_in_wsl(ROOT)
        task = task or self.tasks.currentData()
        if operation == "PPO":
            self.checkpoint_task = task
        self.start_job("wsl.exe", [
            "-d", self.distro, "-u", "ducklab", "--cd", wsl_path, "--exec",
            "env", f"MICRODUCK_TASK={task}", "MICRODUCK_LIVE=1", "bash", "training/mjlab.sh", mode,
            *arguments,
        ], operation)

    def start_job(self, program: str, arguments: list[str], operation: str) -> None:
        if self.process.state() != QProcess.ProcessState.NotRunning:
            return
        self.log.clear()
        self.operation = operation
        self.job_log = ROOT / "runs" / "training-ui" / f"session-{time_ns()}.log"
        self.job_log.parent.mkdir(parents=True, exist_ok=True)
        self.console_decoder = getincrementaldecoder("utf-8")(errors="replace")
        if operation == "PPO":
            self.last_checkpoint = None
            self.first_checkpoint = None
            self.progress = TrainingProgress()
            self.progress_bar.setVisible(True)
            self.progress_bar.setRange(0, 0)
            self.progress_summary.setText("Avvio mjlab tramite WSL2")
            self.reward_plot.samples.clear()
            self.reward_plot.setVisible(False)
            self.live_view.reset()
        self.enable_actions(False)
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
            value = self.progress.consume(value, finished=finished)
            if self.progress.frame is not None:
                try:
                    self.live_view.present(self.progress.frame)
                except (KeyError, RuntimeError, TypeError, ValueError) as exc:
                    self.live_view.caption.setText(str(exc))
            if value or finished:
                self.show_progress()
        if value:
            self.log.moveCursor(QTextCursor.MoveOperation.End)
            self.log.insertPlainText(value)

    def show_progress(self) -> None:
        metrics = self.progress.iterations
        if not metrics:
            if self.progress.gpu:
                self.progress_summary.setText(f"{self.progress.gpu} · inizializzazione degli ambienti")
            return
        self.progress_bar.setRange(0, self.iterations.value())
        self.progress_bar.setValue(len(metrics))
        self.progress_bar.setFormat("%v / %m iterazioni")
        last = next(reversed(metrics.values()))
        details = [self.progress.gpu, f"{self.envs.value()} ambienti"]
        if "steps" in last:
            details.append(f"{last['steps']} passi")
        if "steps_per_second" in last:
            details.append(f"{last['steps_per_second']} passi/s")
        if "reward" in last:
            details.append(f"ricompensa {last['reward']:.2f}")
        self.progress_summary.setText(" · ".join(part for part in details if part))
        rewards = [(iteration + 1, row["reward"]) for iteration, row in metrics.items() if "reward" in row]
        if rewards:
            change = rewards[-1][1] - rewards[0][1]
            if len(rewards) > 1:
                self.progress_summary.setText(self.progress_summary.text() + f" ({change:+.2f} dal primo dato)")
            self.reward_plot.show_series(rewards)
            self.reward_plot.setVisible(True)

    def finished(self, status, reason) -> None:
        self.read(finished=True)
        ok = status == 0 and reason == QProcess.ExitStatus.NormalExit
        if self.operation == "PPO":
            saved = self.find_checkpoints() if ok else []
            self.first_checkpoint = saved[0] if saved else None
            self.last_checkpoint = saved[-1] if saved else None
            self.progress_bar.setVisible(bool(self.progress.iterations))
            self.live_view.finish()
        if self.operation == "Valutazione ONNX" and not ok:
            self.preview_path = None
        self.enable_actions(True)
        if ok and self.operation == "Esportazione confronto" and self.comparison is not None:
            first, final, report = self.comparison
            if not (first.is_file() and final.is_file()):
                self.status.setText("L'esportatore non ha prodotto entrambe le reti.")
                return
            console, flags = python_command("-m", "training.evaluate_onnx", str(final), "--baseline", str(first),
                                            "--out", str(report))
            self.start_job(console, flags, "Confronto checkpoint")
            return
        if ok and self.operation == "Confronto checkpoint" and self.comparison is not None:
            if not self.open_comparison(self.comparison[2]):
                return
            self.status.setText("Confronto checkpoint completato")
            self.status.setToolTip(str(self.comparison[2]))
            return
        if ok and self.operation == "Esportazione ONNX" and not (self.export_path and self.export_path.is_file()):
            self.status.setText("L'esportatore si è chiuso senza salvare il file ONNX.")
            return
        success = "Prova PPO completata" if self.operation == "PPO" else f"{self.operation} completata"
        result = success if ok else f"{self.operation} terminata con codice {status}"
        self.status.setText(result)
        self.status.setToolTip(str(self.job_log) if self.job_log is not None else "")
        if self.last_checkpoint is not None and self.operation == "PPO":
            self.progress_summary.setText(self.progress_summary.text() + f" · {self.last_checkpoint.name} salvato")

    def error(self, _error) -> None:
        if self.operation == "Valutazione ONNX":
            self.preview_path = None
        if self.operation == "PPO":
            self.progress_bar.setVisible(False)
        self.enable_actions(True)
        self.status.setText(self.process.errorString())

    def enable_actions(self, enabled: bool) -> None:
        for item in (self.start_button, self.smoke_button, self.resume_button, self.export_button, self.tasks,
                     self.envs, self.iterations, self.evaluate_button, self.restore_button, self.open_comparison_button):
            item.setEnabled(enabled)
        self.preview_button.setEnabled(enabled and self.preview_path is not None)
        self.evaluate_last_button.setEnabled(enabled and self.export_path is not None and self.export_path.is_file())
        self.export_last_button.setEnabled(enabled and self.last_checkpoint is not None)
        self.compare_button.setEnabled(enabled and self.first_checkpoint is not None and
                                       self.first_checkpoint != self.last_checkpoint and
                                       self.checkpoint_task == VELSTAND_TASK)
        self.update_weight_option()

    def update_weight_option(self) -> None:
        self.pollen_start.setEnabled(self.start_button.isEnabled() and self.tasks.currentData() == VELSTAND_TASK)

    def runs(self) -> Path:
        return Path(f"//wsl.localhost/{self.distro}/opt/microduck/microduck_rl/logs/rsl_rl")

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
