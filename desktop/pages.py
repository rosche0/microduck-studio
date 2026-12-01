"""Functional sensor, training and reference panels."""

import os
from pathlib import Path
import re
from time import time_ns

import mujoco as mj
import numpy as np
from PySide6.QtCore import QProcess, QProcessEnvironment, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap, QTextCursor
from PySide6.QtWidgets import QFileDialog, QComboBox, QFormLayout, QHBoxLayout, QLabel, QPlainTextEdit, QSpinBox, QTextBrowser, QVBoxLayout, QWidget

from desktop.viewport import image_from_rgb
from desktop.widgets import DepthGrid, button, card, label
from desktop.workspace import python_command
from models.sources import ROOT
from simulation.upstream import runtime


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
        form = QFormLayout()
        self.tasks = QComboBox()
        for caption, task in (
            ("VelStand con backlash", "Mjlab-VelStand-Flat-Backlash-MicroDuck"),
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
        self.iterations.setValue(3)
        form.addRow("Task", self.tasks)
        form.addRow("Ambienti CUDA", self.envs)
        form.addRow("Iterazioni", self.iterations)
        option_layout.addLayout(form)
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
        self.status = label("La prova rapida usa VelStand, 32 ambienti e 3 iterazioni.", "muted")
        layout.addLayout(command)
        evaluation = QHBoxLayout()
        self.evaluate_button = button("Valuta ONNX VelStand", self.choose_onnx)
        evaluation.addWidget(self.evaluate_button)
        self.preview_button = button("Prova nel gemello", self.preview_candidate)
        self.preview_button.setEnabled(False)
        evaluation.addWidget(self.preview_button)
        self.restore_button = button("Usa rete Pollen", lambda: self.preview_policy(None))
        evaluation.addWidget(self.restore_button)
        evaluation.addStretch()
        layout.addLayout(evaluation)
        layout.addWidget(self.status)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(1000)
        layout.addWidget(self.log, 1)
        self.distro = os.environ.get("MICRODUCK_WSL_DISTRO", "Microduck-Ubuntu")

    def start(self) -> None:
        self.train()

    def start_smoke(self) -> None:
        self.tasks.setCurrentIndex(0)
        self.envs.setValue(32)
        self.iterations.setValue(3)
        self.train()

    def train(self, checkpoint: Path | None = None) -> None:
        short_run = self.iterations.value() <= 3
        mode = "smoke" if short_run else "train"
        count, steps = str(self.envs.value()), str(self.iterations.value())
        arguments = ["--env.scene.num-envs", count, "--agent.max-iterations", steps]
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

    def export_checkpoint(self, checkpoint: Path) -> None:
        linux_checkpoint = self.linux_checkpoint(checkpoint)
        self.export_path = ROOT / "runs" / "trained" / f"{checkpoint.stem}-{time_ns()}.onnx"
        self.export_path.parent.mkdir(parents=True, exist_ok=True)
        linux_output = self.windows_path_in_wsl(self.export_path)
        self.launch("export", ["--checkpoint-file", linux_checkpoint, "--onnx-file", linux_output], "Esportazione ONNX")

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

    def evaluate_onnx(self, path: Path) -> None:
        if self.process.state() != QProcess.ProcessState.NotRunning:
            return
        self.preview_path = path.resolve()
        console, arguments = python_command("-m", "training.evaluate_onnx", str(self.preview_path))
        self.start_job(console, arguments, "Valutazione ONNX")

    def preview_candidate(self) -> None:
        if self.preview_path is not None:
            self.preview_policy(self.preview_path)

    def launch(self, mode: str, arguments: list[str], operation: str) -> None:
        wsl_path = self.windows_path_in_wsl(ROOT)
        task = self.tasks.currentData()
        self.start_job("wsl.exe", [
            "-d", self.distro, "-u", "ducklab", "--cd", wsl_path, "--exec",
            "env", f"MICRODUCK_TASK={task}", "bash", "training/mjlab.sh", mode,
            *arguments,
        ], operation)

    def start_job(self, program: str, arguments: list[str], operation: str) -> None:
        if self.process.state() != QProcess.ProcessState.NotRunning:
            return
        self.log.clear()
        self.operation = operation
        self.enable_actions(False)
        self.status.setText(f"{operation} in corso")
        self.process.setProgram(program)
        self.process.setWorkingDirectory(str(ROOT))
        environment = QProcessEnvironment.systemEnvironment()
        environment.insert("WSL_UTF8", "1")
        self.process.setProcessEnvironment(environment)
        self.process.setArguments(arguments)
        self.process.start()

    def read(self) -> None:
        value = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        self.log.moveCursor(QTextCursor.MoveOperation.End)
        self.log.insertPlainText(value)

    def finished(self, status, reason) -> None:
        self.read()
        ok = status == 0 and reason == QProcess.ExitStatus.NormalExit
        if self.operation == "Valutazione ONNX" and not ok:
            self.preview_path = None
        self.enable_actions(True)
        if ok and self.operation == "Esportazione ONNX" and not (self.export_path and self.export_path.is_file()):
            self.status.setText("L'esportatore si è chiuso senza salvare il file ONNX.")
            return
        success = "Prova PPO completata" if self.operation == "PPO" else f"{self.operation} completata"
        self.status.setText(success if ok else f"{self.operation} terminata con codice {status}")

    def error(self, _error) -> None:
        if self.operation == "Valutazione ONNX":
            self.preview_path = None
        self.enable_actions(True)
        self.status.setText(self.process.errorString())

    def enable_actions(self, enabled: bool) -> None:
        for item in (self.start_button, self.smoke_button, self.resume_button, self.export_button,
                     self.evaluate_button, self.restore_button):
            item.setEnabled(enabled)
        self.preview_button.setEnabled(enabled and self.preview_path is not None)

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
