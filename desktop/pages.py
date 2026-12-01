"""Functional sensor, training and reference panels."""

import os
from pathlib import Path
import re

import mujoco as mj
import numpy as np
from PySide6.QtCore import QProcess, QProcessEnvironment, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap, QTextCursor
from PySide6.QtWidgets import QFileDialog, QComboBox, QFormLayout, QHBoxLayout, QLabel, QPlainTextEdit, QSpinBox, QTextBrowser, QVBoxLayout, QWidget

from desktop.viewport import image_from_rgb
from desktop.widgets import DepthGrid, button, card, label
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
    def __init__(self) -> None:
        super().__init__()
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.readyReadStandardOutput.connect(self.read)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.error)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        heading = label("PPO locale tramite mjlab e MuJoCo Warp")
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
        self.start_button = button("Avvia PPO", self.start, primary=True)
        command.addWidget(self.start_button)
        self.resume_button = button("Riprendi checkpoint", lambda: self.choose_checkpoint("resume"))
        self.export_button = button("Esporta ONNX", lambda: self.choose_checkpoint("export"))
        command.addWidget(self.resume_button)
        command.addWidget(self.export_button)
        command.addWidget(button("Apri log e checkpoint", self.open_runs))
        command.addStretch()
        self.status = label("TensorBoard locale", "muted")
        layout.addLayout(command)
        layout.addWidget(self.status)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(1000)
        layout.addWidget(self.log, 1)
        self.distro = os.environ.get("MICRODUCK_WSL_DISTRO", "Microduck-Ubuntu")

    def start(self) -> None:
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
        self.launch("export", ["--checkpoint-file", self.linux_checkpoint(checkpoint)], "Esportazione ONNX")

    def launch(self, mode: str, arguments: list[str], operation: str) -> None:
        if self.process.state() != QProcess.ProcessState.NotRunning:
            return
        self.log.clear()
        project = ROOT.as_posix()
        wsl_path = f"/mnt/{project[0].lower()}{project[2:]}"
        self.operation = operation
        self.enable_actions(False)
        self.status.setText(f"{operation} in corso")
        self.process.setProgram("wsl.exe")
        environment = QProcessEnvironment.systemEnvironment()
        environment.insert("WSL_UTF8", "1")
        self.process.setProcessEnvironment(environment)
        task = self.tasks.currentData()
        self.process.setArguments([
            "-d", self.distro, "-u", "ducklab", "--cd", wsl_path, "--exec",
            "env", f"MICRODUCK_TASK={task}", "bash", "training/mjlab.sh", mode,
            *arguments,
        ])
        self.process.start()

    def read(self) -> None:
        value = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        self.log.moveCursor(QTextCursor.MoveOperation.End)
        self.log.insertPlainText(value)

    def finished(self, status, _reason) -> None:
        self.read()
        self.enable_actions(True)
        success = "Prova PPO completata" if self.operation == "PPO" else "Esportazione ONNX completata"
        self.status.setText(success if status == 0 else f"{self.operation} terminata con codice {status}")

    def error(self, _error) -> None:
        self.enable_actions(True)
        self.status.setText(self.process.errorString())

    def enable_actions(self, enabled: bool) -> None:
        for item in (self.start_button, self.resume_button, self.export_button):
            item.setEnabled(enabled)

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
