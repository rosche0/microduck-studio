"""Italian command input, nonverbal feedback and on-device vision."""

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
from threading import Event

from PySide6.QtCore import QProcess, QTimer, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox,
    QPlainTextEdit, QVBoxLayout, QWidget,
)

from ai.assistant import Assistant, HAPPY, LOOK_AROUND, normalized, request_for, vision_summary
from ai.install import available
from ai.sounds import Cue, emit
from ai.vision import image_rgb
from ai.voice import record
from desktop.viewport import image_from_rgb
from desktop.widgets import button, card, label
from models.paths import ASSISTANT_DATA, INSTALLED
from models.sources import ROOT


class AssistantPanel(QWidget):
    def __init__(self, *, capture, seated, drive, stop, parent=None) -> None:
        super().__init__(parent)
        location = Path(os.environ.get("MICRODUCK_ASSISTANT_DATA", ASSISTANT_DATA))
        self.engine = Assistant(location)
        self.capture, self.seated, self.drive, self.stop = capture, seated, drive, stop
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="microduck-ai")
        self.future = None
        self.recording_stop = None
        self.latest = None
        self.detections = []
        self.last_cue = None
        self.last_played_frames = 0
        self.install_process = QProcess(self)
        self.install_process.setWorkingDirectory(str(ROOT))
        self.install_process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.install_process.readyReadStandardOutput.connect(self.show_install_progress)
        self.install_process.finished.connect(self.install_finished)
        self.install_process.errorOccurred.connect(
            lambda _: self.status.setText(self.install_process.errorString()),
        )
        self.install_log = location / "install.log"
        self.setup_ui()
        self.timer = QTimer(self)
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.poll)
        self.timer.start()
        self.refresh_models()

    def setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        bar = QHBoxLayout()
        self.status = label("", "muted")
        self.status.setWordWrap(True)
        bar.addWidget(self.status, 1)
        self.install_button = button("Installa modelli", self.install_models)
        bar.addWidget(self.install_button)
        layout.addLayout(bar)
        split = QHBoxLayout()
        chat, chat_layout = card("Comandi e trascrizioni")
        self.history = QPlainTextEdit()
        self.history.setReadOnly(True)
        self.history.setMaximumBlockCount(300)
        for item in self.engine.memory.recent(12):
            self.add_event(item["transcript"], item["cue"])
        chat_layout.addWidget(self.history, 1)
        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Scrivi un comando, per esempio Cammina avanti")
        self.input.setMaxLength(700)
        self.input.returnPressed.connect(self.send)
        row.addWidget(self.input, 1)
        self.send_button = button("Invia", self.send, primary=True)
        row.addWidget(self.send_button)
        chat_layout.addLayout(row)
        voice_row = QHBoxLayout()
        self.mic_button = button("Parla", self.microphone)
        voice_row.addWidget(self.mic_button)
        self.audio_button = button("Apri audio", self.audio_file)
        voice_row.addWidget(self.audio_button)
        self.audio_enabled = QCheckBox("Versi attivi")
        self.audio_enabled.setChecked(True)
        voice_row.addWidget(self.audio_enabled, 1)
        chat_layout.addLayout(voice_row)
        sounds = QHBoxLayout()
        self.cues = QComboBox()
        for cue in Cue:
            self.cues.addItem(cue.value, cue.value)
        sounds.addWidget(self.cues, 1)
        sounds.addWidget(button("Ascolta verso", self.audition))
        sounds.addWidget(button("Cancella comandi", self.clear_commands))
        chat_layout.addLayout(sounds)
        self.motion = QCheckBox("Abilita i comandi vocali e testuali nel simulatore")
        self.motion.toggled.connect(lambda enabled: None if enabled else self.stop())
        chat_layout.addWidget(self.motion)
        chat_layout.addWidget(button("Ferma il gemello", self.halt))
        split.addWidget(chat, 3)

        visual, visual_layout = card("Visione")
        self.preview = QLabel("Acquisisci un fotogramma o apri un'immagine.")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(270, 225)
        visual_layout.addWidget(self.preview, 1)
        self.findings = label("", "muted")
        self.findings.setWordWrap(True)
        visual_layout.addWidget(self.findings)
        row = QHBoxLayout()
        self.camera_button = button("Camera del gemello", self.analyze_camera, primary=True)
        self.image_button = button("Apri immagine", self.open_image)
        row.addWidget(self.camera_button)
        row.addWidget(self.image_button)
        visual_layout.addLayout(row)
        faces = QHBoxLayout()
        self.enroll_button = button("Registra volto", self.enroll)
        faces.addWidget(self.enroll_button)
        faces.addWidget(button("Cancella volti", self.clear_faces))
        visual_layout.addLayout(faces)
        split.addWidget(visual, 2)
        layout.addLayout(split, 1)
        self.requires_models = (self.audio_button, self.camera_button, self.image_button, self.enroll_button)

    def add_event(self, text: str, cue: str) -> None:
        self.history.appendPlainText(f"{text}\n{cue}\n")

    @property
    def busy(self) -> bool:
        return self.future is not None or self.install_process.state() != QProcess.ProcessState.NotRunning

    def refresh_models(self) -> None:
        self.ready_models = available()
        if self.ready_models:
            message = "Voce e visione locali disponibili"
        elif INSTALLED:
            message = "Ripeti il setup per ripristinare i modelli di voce e visione."
        else:
            message = "Installa i modelli locali per voce e visione."
        self.install_button.setVisible(not self.ready_models and not INSTALLED)
        self.status.setText(message)
        self.refresh_buttons()

    def refresh_buttons(self) -> None:
        for item in self.requires_models:
            item.setEnabled(self.ready_models and not self.busy)
        self.send_button.setEnabled(not self.busy)
        self.mic_button.setEnabled(self.recording_stop is not None or (self.ready_models and not self.busy))
        self.mic_button.setText("Termina registrazione" if self.recording_stop is not None else "Parla")

    def install_models(self) -> None:
        import sys

        if self.busy:
            return
        self.status.setText("Installazione e verifica SHA-256 dei modelli locali…")
        executable = Path(sys.executable)
        console = executable.with_name("python.exe")
        self.install_process.start(str(console if console.exists() else executable), ["-m", "ai.install"])
        self.refresh_buttons()

    def show_install_progress(self) -> None:
        data = bytes(self.install_process.readAllStandardOutput())
        if data:
            with self.install_log.open("ab") as log:
                log.write(data)
            output = data.decode("utf-8", errors="replace").strip().splitlines()
            if output:
                self.status.setText(output[-1])

    def install_finished(self, exit_code, _status) -> None:
        self.show_install_progress()
        self.refresh_models()
        if exit_code:
            self.status.setText(f"Installazione interrotta. Dettagli in {self.install_log}")

    def schedule(self, status, task, done) -> None:
        if self.busy:
            return
        self.status.setText(status)
        self.future = self.executor.submit(task)
        self.done = done
        self.refresh_buttons()

    def poll(self) -> None:
        if self.future is None or not self.future.done():
            return
        finished, done = self.future, self.done
        self.future, self.recording_stop = None, None
        self.refresh_buttons()
        try:
            done(finished.result())
        except Exception as exc:
            self.status.setText(str(exc))

    def send(self) -> None:
        if self.busy:
            return
        text = self.input.text().strip()
        if text:
            self.input.clear()
            self.receive(text)

    def receive(self, text: str) -> None:
        if not text:
            self.feedback(Cue.ERROR, "Campione senza voce riconoscibile.")
            return
        request = request_for(text, seated=self.seated())
        phrase = normalized(text)
        if request is not None:
            accepted, status = self.drive(request, self.motion.isChecked())
            self.feedback(Cue.CONFIRM if accepted else Cue.ERROR, status, text)
        elif phrase in HAPPY:
            self.feedback(Cue.HAPPY, "Espressione di felicità.", text)
        elif phrase in LOOK_AROUND and self.ready_models:
            self.analyze_camera(utterance=text)
        else:
            self.feedback(Cue.ERROR, "Comando non riconosciuto.", text)

    def feedback(self, cue: Cue, status: str, text: str | None = None, *, force_audio: bool = False) -> None:
        self.last_cue = cue
        self.last_played_frames = 0
        if text is not None:
            self.engine.memory.append(text, cue.value)
            self.add_event(text, cue.value)
        self.status.setText(status)
        if self.audio_enabled.isChecked() or force_audio:
            def played(frames):
                self.last_played_frames = frames
                self.status.setText(status)
            self.schedule(f"{cue.value} · riproduzione del verso Pollen", lambda: emit(cue), played)

    def audition(self) -> None:
        if not self.busy:
            cue = Cue(self.cues.currentData())
            self.feedback(cue, f"{cue.value} · versione originale Pollen", force_audio=True)

    def microphone(self) -> None:
        if self.recording_stop is not None:
            self.recording_stop.set()
            return
        if not self.busy:
            event = self.recording_stop = Event()
            self.schedule("Microfono attivo. Premi di nuovo per terminare.", self._capture_and_decode(event),
                          lambda transcript: self.receive(transcript.text))

    def _capture_and_decode(self, event):
        return lambda: self.engine.voice.transcribe(record(event))

    def audio_file(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(self, "Apri registrazione", "",
                                                 "Audio (*.wav *.mp3 *.m4a *.ogg *.flac)")
        if filename:
            self.transcribe_file(Path(filename))

    def transcribe_file(self, path: Path) -> None:
        self.schedule("Trascrizione Whisper…", lambda: self.engine.voice.transcribe(path),
                      lambda transcript: self.receive(transcript.text))

    def analyze_camera(self, *, utterance: str | None = None) -> None:
        if self.busy:
            return
        try:
            rgb, source, ball_scene = self.capture()
            self.analyze(lambda: rgb, source, ball_scene=ball_scene, utterance=utterance)
        except (RuntimeError, ValueError, OSError) as exc:
            self.feedback(Cue.ERROR, str(exc), utterance)

    def open_image(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(self, "Apri immagine", "",
                                                 "Immagini (*.jpg *.jpeg *.png *.bmp *.webp)")
        if filename:
            self.analyze(lambda: image_rgb(Path(filename)), Path(filename).name)

    def analyze(self, load, caption: str, *, ball_scene: bool = False, utterance: str | None = None) -> None:
        def detect():
            rgb = load()
            return rgb, self.engine.vision.analyze(rgb, self.engine.memory.faces(), ball_scene=ball_scene)

        self.schedule("Analisi visiva…", detect, lambda result: self.show_vision(*result, caption, utterance))

    def show_vision(self, rgb, detections, source: str, utterance: str | None) -> None:
        self.latest, self.detections = source, detections
        pixmap = QPixmap.fromImage(image_from_rgb(rgb))
        pixmap = pixmap.scaled(self.preview.size(), Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
        scale_x, scale_y = pixmap.width() / rgb.shape[1], pixmap.height() / rgb.shape[0]
        with QPainter(pixmap) as painter:
            painter.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
            for item in detections:
                x, y, x1, y1 = [round(v * s) for v, s in zip(item.xyxy, (scale_x, scale_y) * 2)]
                painter.setPen(QPen(QColor("#73e5c4" if item.source == "YOLOX" else "#ffd080"), 2))
                painter.drawRect(x, y, x1 - x, y1 - y)
                painter.drawText(x + 2, max(12, y - 3), f"{item.label} {item.score:.2f}")
        self.preview.setPixmap(pixmap)
        self.findings.setText(vision_summary(detections))
        self.feedback(Cue.CURIOUS, f"Analisi di {source} completata", utterance)

    def enroll(self) -> None:
        name, ok = QInputDialog.getText(self, "Profilo locale", "Nome della persona che ha dato il consenso")
        if not ok or not name.strip():
            return
        filename, _ = QFileDialog.getOpenFileName(self, "Foto con un solo volto", "",
                                                 "Immagini (*.jpg *.jpeg *.png *.webp)")
        if filename:
            self.schedule("Elaborazione del volto…", lambda: self.enroll_image(name, Path(filename)),
                          lambda alias: self.status.setText(f"Profilo {alias} registrato in locale"))

    def enroll_image(self, name: str, path: Path) -> str:
        faces = self.engine.vision.face_embeddings(image_rgb(path))
        if len(faces) != 1:
            raise ValueError(f"Scegli un'immagine con un solo volto nitido. Rilevati {len(faces)} volti.")
        self.engine.memory.enroll_face(name, faces[0][1])
        return name

    def clear_faces(self) -> None:
        if not self.busy and QMessageBox.question(self, "Cancella volti", "Eliminare tutti i profili facciali locali?") == QMessageBox.StandardButton.Yes:
            self.engine.memory.clear_faces()
            self.preview.clear()
            self.latest, self.detections = None, []
            self.findings.clear()
            self.status.setText("Profili locali eliminati.")

    def clear_commands(self) -> None:
        if not self.busy and QMessageBox.question(self, "Cancella comandi", "Eliminare la cronologia locale?") == QMessageBox.StandardButton.Yes:
            self.engine.memory.clear_commands()
            self.history.clear()

    def disarm(self) -> None:
        self.motion.setChecked(False)

    def halt(self) -> None:
        self.disarm()
        self.stop()

    def shutdown(self) -> None:
        self.timer.stop()
        self.executor.shutdown(wait=True, cancel_futures=True)
