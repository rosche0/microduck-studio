"""Engineering workspace panels for the Windows desktop."""

from collections import deque
import os
from pathlib import Path
import shutil
import sys

from PySide6.QtCore import QProcess, QProcessEnvironment, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QFormLayout, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QPlainTextEdit, QSizePolicy, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from desktop.widgets import button, card, decimal, label
from manufacturing.bom import SOURCE, estimate, load, money
from models.paths import CAD, INSTALLED, RUNS
from models.sources import ROOT, SOURCES
from simulation.upstream import inference


def open_path(path: Path) -> bool:
    return path.exists() and QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.resolve())))


def python_command(*args: str) -> tuple[str, list[str]]:
    executable = Path(sys.executable)
    console = executable.with_name("python.exe")
    flags = ["-B", *args] if INSTALLED else list(args)
    return str(console if console.is_file() else executable), flags


def wsl_path(path: Path) -> str:
    path = path.resolve()
    project = path.as_posix()
    if not path.drive or project[1:3] != ":/":
        raise ValueError("Il runtime WSL richiede una cartella Windows su un'unità locale.")
    return f"/mnt/{project[0].lower()}{project[2:]}"


def wsl_command(script: str, *args: str) -> tuple[str, list[str]]:
    distro = os.getenv("MICRODUCK_WSL_DISTRO", "Microduck-Ubuntu")
    return "wsl.exe", ["-d", distro, "-u", "ducklab", "--cd", wsl_path(ROOT), "--exec",
                       "env", "PYTHONDONTWRITEBYTECODE=1", "bash", script, *args]


class Overview(QWidget):
    def __init__(self, navigate) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        launch, content = card("")
        launch.setObjectName("welcomeCard")
        row = QHBoxLayout()
        row.setSpacing(24)
        actions = QVBoxLayout()
        actions.setSpacing(11)
        actions.addStretch(1)
        actions.addWidget(label("Il tuo Microduck", "heroTitle"))
        prompt = label("Fallo camminare, mettine alla prova l’equilibrio o addestra una nuova camminata.", "welcomeCopy")
        prompt.setWordWrap(True)
        actions.addWidget(prompt)
        self.control = button("Apri Simula", lambda: navigate("Gemello digitale"), primary=True)
        self.control.setMinimumHeight(36)
        self.learn = button("Addestra la camminata", lambda: navigate("Addestramento"))
        self.guide = button("Guida rapida", lambda: navigate("Guida"))
        for action in (self.control, self.learn, self.guide):
            actions.addWidget(action)
        actions.addStretch(1)
        row.addLayout(actions, 4)
        self.preview = QLabel()
        self.preview.setObjectName("overviewImage")
        self.preview.setAccessibleName("Microduck nella scena simulata")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(320, 235)
        self.preview.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        row.addWidget(self.preview, 6)
        content.addLayout(row)
        layout.addWidget(launch)
        dashboard = QGridLayout()
        self.values = {}
        for index, title in enumerate(("Ambiente", "Quota HOME", "Massa simulata", "Attuatori",
                                       "Tempo simulato", "Velocità del tronco")):
            panel, content = card(title)
            self.values[title] = label("", "statValue")
            content.addWidget(self.values[title])
            dashboard.addWidget(panel, index // 3, index % 3)
        layout.addLayout(dashboard)
        view, content = card("Sessione")
        activity = QHBoxLayout()
        self.session = label("", "muted")
        self.session.setWordWrap(True)
        activity.addWidget(self.session, 1)
        self.compare = button("Apri i risultati", lambda: navigate("Risultati"))
        activity.addWidget(self.compare)
        content.addLayout(activity)
        layout.addWidget(view)
        layout.addStretch()

    def set_preview(self, image) -> None:
        height = min(image.height(), round(image.width() / 2.2))
        crop = image.copy(0, (image.height() - height) // 2, image.width(), height)
        self.preview.setPixmap(QPixmap.fromImage(crop).scaled(
            600, 265, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation,
        ))

    def refresh(self, scene: str, twin, home: dict, running: bool) -> None:
        state = twin.state()
        values = (
            scene.split(" · ", 1)[0], f"{home['aabb_size_m'][2] * 1000:.3f} mm", f"{home['mass_kg'] * 1000:.2f} g",
            str(len(twin.motor_names)), f"{state['time_s']:.2f} s", f"{state['velocity_trunk_mps'][0]:+.3f} m/s",
        )
        for widget, value in zip(self.values.values(), values):
            widget.setText(value)
        contacts = "1 contatto" if state["contacts"] == 1 else f"{state['contacts']} contatti"
        self.session.setText(
            f"{'In esecuzione' if running else 'In pausa'} · {state['policy']} · "
            f"{'Coppia attiva' if twin.torque else 'Coppia disinserita'} · {contacts}.\n"
            f"BAM {twin.voltage:.2f} V · Ritardo {twin.delay_ticks} cicli · "
            f"Baricentro Z {state['center_of_mass_m'][2] * 1000:.1f} mm."
        )


class Environment(QWidget):
    def __init__(self, apply) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        setup, content = card("Parametri MuJoCo e BAM")
        form = QFormLayout()
        upstream = inference()
        self.voltage = decimal(*upstream.BAM_VIN_RANGE, 0.1, " V")
        self.voltage.setValue(7.4)
        self.sag = decimal(*upstream.BAM_VIN_DROP_GAIN_RANGE, 0.01)
        self.sag.setValue(0.1)
        self.delay = QSpinBox()
        self.delay.setRange(0, 5)
        self.sliding = decimal(0.5, 1.5, 0.05, "×")
        self.sliding.setValue(1.0)
        self.backlash = QCheckBox("Includi il gioco nella lettura encoder")
        for name, widget in (("Tensione virtuale", self.voltage), ("Guadagno calo BAM", self.sag),
                             ("Ritardo a 50 Hz", self.delay), ("Attrito radente delle suole", self.sliding)):
            form.addRow(name, widget)
        content.addLayout(form)
        content.addWidget(self.backlash)
        self.status = label("Applicare i parametri ripristina la scena in HOME.", "muted")
        self.status.setWordWrap(True)
        self.apply_button = button("Applica e ripristina scena", apply, primary=True)
        content.addWidget(self.apply_button)
        content.addWidget(self.status)
        layout.addWidget(setup)
        layout.addStretch()

    def values(self) -> dict:
        return {"voltage": self.voltage.value(), "sag": self.sag.value(), "delay_ticks": self.delay.value(),
                "encoder_backlash": self.backlash.isChecked(), "sliding_friction_scale": self.sliding.value()}


class JobPanel(QWidget):
    def __init__(self, title: str) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        panel, content = card(title)
        self.actions = QHBoxLayout()
        content.addLayout(self.actions)
        self.status = label("", "muted")
        self.status.setWordWrap(True)
        content.addWidget(self.status)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(1200)
        content.addWidget(self.log, 1)
        layout.addWidget(panel, 1)
        self.process = QProcess(self)
        self.process.setWorkingDirectory(str(ROOT))
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONIOENCODING", "utf-8")
        env.insert("WSL_UTF8", "1")
        self.process.setProcessEnvironment(env)
        self.process.readyReadStandardOutput.connect(self.read)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.error)
        self.pending = deque()
        self.result = None

    @property
    def busy(self) -> bool:
        return bool(self.pending) or self.process.state() != QProcess.ProcessState.NotRunning

    def run(self, steps) -> None:
        if self.busy:
            return
        self.log.clear()
        self.result = None
        self.pending.extend(steps)
        self.status.setText("In esecuzione…")
        self.advance()

    def advance(self) -> None:
        program, args = self.pending.popleft()
        self.process.start(program, args)

    def read(self) -> None:
        text = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace")
        if text:
            self.log.moveCursor(QTextCursor.MoveOperation.End)
            self.log.insertPlainText(text)

    def finished(self, code, status) -> None:
        self.read()
        if code == 0 and status == QProcess.ExitStatus.NormalExit and self.pending:
            self.advance()
            return
        self.pending.clear()
        self.result = code if status == QProcess.ExitStatus.NormalExit else -1
        self.status.setText("Operazione completata." if self.result == 0 else
                            f"Operazione interrotta. Codice {self.result}.")

    def error(self, error) -> None:
        if error == QProcess.ProcessError.FailedToStart:
            self.pending.clear()
            self.result = -1
            self.status.setText(self.process.errorString())

    def open(self, path: Path) -> None:
        if not open_path(path):
            self.status.setText(f"Percorso non disponibile: {path}")


class Diagnostics(JobPanel):
    def __init__(self) -> None:
        super().__init__("Collaudo del gemello")
        self.run_button = button("Esegui collaudo", self.check, primary=True)
        self.actions.addWidget(self.run_button)
        self.actions.addWidget(button("Apri evidenze", lambda: self.open(RUNS / "reference")))
        self.actions.addWidget(button("Collaudo di riferimento",
                                      lambda: self.open(ROOT / "documentation" / "collaudo.md")))
        self.status.setText("Verifica fonti, HOME, marcia nominale, robustezza e presa con sollevamento.")

    def check(self) -> None:
        folder = RUNS / "reference"
        self.run([python_command("-m", "models.sources", "--verify"),
                  python_command("-m", "mechanical.verify_home", "--out", str(folder / "home-position.json")),
                  python_command("-m", "simulation.verify_gait", "--out", str(folder / "gait-tracking.json")),
                  python_command("-m", "simulation.verify_lift", "--out", str(folder / "lift"))])


class Electronics(JobPanel):
    def __init__(self, reference) -> None:
        super().__init__("HAT D1 · riferimento Pollen")
        self.report_dir = RUNS / "electronics"
        self.verify_button = button("Esegui KiCad e SPICE", self.verify_circuits, primary=True)
        self.actions.addWidget(self.verify_button)
        self.actions.addWidget(button("Apri schema SVG", lambda: self.open(self.report_dir / "schema")))
        self.actions.addWidget(button("Apri PCB SVG", lambda: self.open(self.report_dir / "pcb-d1.svg")))
        self.actions.addWidget(button("File KiCad", lambda: self.open(SOURCES / "elec_RPI_Robot_HAT")))
        self.status.setText("Esporta gli schemi e controlla la HAT pubblica con KiCad e ngspice su WSL2.")
        reference.show_file("electronics/README.md")
        self.layout().addWidget(reference, 1)

    def verify_circuits(self) -> None:
        try:
            self.run([wsl_command("electronics/verify-hat.sh", wsl_path(self.report_dir))])
        except ValueError as exc:
            self.status.setText(str(exc))


class RuntimePanel(JobPanel):
    def __init__(self) -> None:
        super().__init__("Runtime Pollen in simulazione WSL2")
        self.runtime_button = button("Collauda runtime virtuale", self.verify_runtime, primary=True)
        self.actions.addWidget(self.runtime_button)
        self.actions.addWidget(button("Apri firmware", lambda: self.open(ROOT / "firmware")))
        self.status.setText("Avvia e chiude robotd e il BodyServer ufficiali, con misure di loop e marcia su WSL2.")

    def verify_runtime(self) -> None:
        try:
            self.run([wsl_command("firmware/verify-upstream.sh")])
        except ValueError as exc:
            self.status.setText(str(exc))


def freecad_python(preference: Path | None = None) -> Path | None:
    configured = os.getenv("MICRODUCK_FREECAD_PYTHON")
    if configured:
        candidate = Path(configured)
        if candidate.is_file():
            return candidate
    if preference is not None and preference.is_file():
        return preference
    bases = [ROOT.parents[1] / "work" / "freecad", Path(os.getenv("ProgramFiles", "C:/Program Files"))]
    return next((tool for base in bases for tool in base.glob("FreeCAD*/bin/python.exe") if tool.is_file()), None)


class Manufacturing(JobPanel):
    def __init__(self) -> None:
        super().__init__("Assiemi FreeCAD e parti di riferimento")
        self.freecad_config = RUNS.parent / "config" / "freecad-python.txt"
        self.destination = CAD
        self.export_button = button("Esporta assiemi HOME", self.choose_destination, primary=True)
        self.actions.addWidget(self.export_button)
        self.choose_freecad_button = button("Scegli FreeCAD", self.choose_freecad)
        self.actions.addWidget(self.choose_freecad_button)
        self.open_cad_button = button("Apri CAD locale", lambda: self.open(self.destination))
        self.actions.addWidget(self.open_cad_button)
        self.actions.addWidget(button("Note di produzione",
                                      lambda: self.open(ROOT / "manufacturing" / "README.md")))
        self.parts_checkbox = QCheckBox("Includi le parti STEP e STL validate")
        self.parts_checkbox.setChecked(True)
        self.actions.addWidget(self.parts_checkbox)
        self.status.setText("Esporta e riapre gli assiemi Alpha e Becco quotati a 250 mm.")

    def selected_freecad(self) -> Path | None:
        try:
            preference = Path(self.freecad_config.read_text(encoding="utf-8").strip())
        except OSError:
            preference = None
        return freecad_python(preference)

    def choose_freecad(self) -> None:
        current = self.selected_freecad()
        filename, _ = QFileDialog.getOpenFileName(self, "Scegli il Python incluso in FreeCAD",
                                                  str(current or Path.home()), "Python FreeCAD (python.exe)")
        if filename:
            self.save_freecad_path(Path(filename))

    def save_freecad_path(self, executable: Path) -> bool:
        if executable.name.casefold() != "python.exe" or not executable.with_name("FreeCAD.exe").is_file():
            self.status.setText("Scegli il file bin/python.exe nella cartella di FreeCAD.")
            return False
        try:
            self.freecad_config.parent.mkdir(parents=True, exist_ok=True)
            self.freecad_config.write_text(str(executable.resolve()) + "\n", encoding="utf-8")
        except OSError as exc:
            self.status.setText(str(exc))
            return False
        self.status.setText("FreeCAD configurato. Puoi esportare gli assiemi HOME.")
        return True

    def choose_destination(self) -> None:
        if not self.busy:
            if self.selected_freecad() is None:
                self.status.setText("Usa Scegli FreeCAD e indica il suo bin/python.exe.")
                return
            try:
                self.destination.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                self.status.setText(str(exc))
                return
            result = QFileDialog.getExistingDirectory(self, "Destinazione FreeCAD", str(self.destination))
            if result:
                self.export(Path(result))

    def export(self, destination: Path) -> None:
        freecad = self.selected_freecad()
        if freecad is None:
            self.status.setText("Usa Scegli FreeCAD e indica il suo bin/python.exe.")
            return
        self.destination = destination
        steps = []
        for folder, args in (("home250", []), ("home250-becco", ["--jaw"])):
            out = destination / folder
            bindings = str(out / "bindings.json")
            steps.append(python_command("-m", "mechanical.export_reference", bindings, "--home-250", *args))
            solids = [] if self.parts_checkbox.isChecked() and not args else ["--assembly-only"]
            steps.append((str(freecad), ["-B", str(ROOT / "mechanical" / "freecad_reference.py"),
                                         *solids, bindings, str(out)]))
        self.run(steps)


class PartsPanel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.quote = load()
        fields = ("Sistema", "Componente", "Qtà", "Unitario", "Subtotale", "Fornitore")
        self.parts = [
            (p.category, p.component, str(p.quantity) if p.quantity else "Da definire", money(p.unit_eur),
             money(p.line_eur), p.supplier or p.evidence)
            for p in self.quote
        ]
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filtra per sistema, componente o provenienza")
        self.search.textChanged.connect(self.filter)
        layout.addWidget(self.search)
        self.table = QTableWidget(len(self.parts), len(fields))
        self.table.setHorizontalHeaderLabels(fields)
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(self.table.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(self.table.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        for row, values in enumerate(self.parts):
            for col, value in enumerate(values):
                cell = QTableWidgetItem(value)
                item = self.quote[row]
                cell.setToolTip(f"{item.evidence}\n{item.note}")
                if col in (2, 3, 4):
                    cell.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight)
                self.table.setItem(row, col, cell)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table, 1)
        row = QHBoxLayout()
        totals = estimate(self.quote, "prototipo")
        bench = estimate(self.quote, "banco")
        self.status = label(
            f"Subtotale prototipo {money(totals['subtotal_eur'])} · {totals['priced_lines']} voci prezzate · "
            f"{len(totals['open_lines'])} aperte. Banco {money(bench['subtotal_eur'])}. "
            "Listini del 1 dicembre 2026, spedizione esclusa.", "muted",
        )
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.row_details = label("", "muted")
        self.row_details.setWordWrap(True)
        row.addWidget(self.row_details, 1)
        self.source_button = button("Apri fonte", self.open_source)
        self.source_button.setEnabled(False)
        row.addWidget(self.source_button)
        row.addWidget(button("Esporta CSV", self.export))
        row.addWidget(button("Riferimento Pollen", lambda: open_path(ROOT / "electronics" / "bom-reference.csv")))
        layout.addLayout(row)
        self.table.currentCellChanged.connect(self.update_selection)

    def filter(self, text: str) -> None:
        value = text.strip().casefold()
        for row, fields in enumerate(self.parts):
            item = self.quote[row]
            self.table.setRowHidden(row, value not in " ".join((*fields, item.evidence, item.note)).casefold())
        current = self.table.currentRow()
        if current >= 0 and self.table.isRowHidden(current):
            self.table.setCurrentCell(-1, -1)

    def update_selection(self, row, _col, _old_row, _old_col) -> None:
        part = self.quote[row] if row >= 0 else None
        self.source_button.setEnabled(bool(part and part.source_url))
        self.row_details.setText(f"{part.evidence}. {part.note}" if part else "")

    def open_source(self) -> None:
        row = self.table.currentRow()
        if row >= 0 and self.quote[row].source_url:
            QDesktopServices.openUrl(QUrl(self.quote[row].source_url))

    def export(self) -> None:
        filename, _ = QFileDialog.getSaveFileName(self, "Esporta distinta costi", "Microduck-distinta.csv", "CSV (*.csv)")
        if filename:
            try:
                self.export_to(Path(filename))
                self.row_details.setText(f"Distinta salvata in {filename}")
            except OSError as exc:
                self.row_details.setText(str(exc))

    def export_to(self, destination: Path) -> None:
        shutil.copyfile(SOURCE, destination)
