"""The Project dashboard and its native export actions."""

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFileDialog, QGridLayout, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget,
)

from desktop.project_pdf import export_pdf
from desktop.project_stats import Snapshot
from desktop.widgets import button, card, label
from desktop.workspace import open_path
from models.paths import RUNS


class Project(QWidget):
    def __init__(self, measure) -> None:
        super().__init__()
        self.measure = measure
        self.snapshot: Snapshot | None = None
        self.last_pdf: Path | None = None
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.timestamp = label("", "muted")
        self.timestamp.setWordWrap(True)
        row.addWidget(self.timestamp, 1)
        row.addWidget(button("Aggiorna", self.refresh))
        self.open_button = button("Apri ultimo PDF", self.open_pdf)
        self.open_button.setEnabled(False)
        row.addWidget(self.open_button)
        self.export_button = button("Esporta rapporto PDF", self.choose_pdf, primary=True)
        row.addWidget(self.export_button)
        root.addLayout(row)
        self.status = label("", "metric")
        self.status.setWordWrap(True)
        self.status.hide()
        root.addWidget(self.status)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        root.addWidget(self.scroll, 1)

    def notice(self, value: str, *, error=False) -> None:
        self.status.setText(value)
        self.status.setObjectName("error" if error else "metric")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.show()

    def refresh(self) -> None:
        self.snapshot = None
        try:
            data = self.measure()
        except (OSError, KeyError, TypeError, RuntimeError, ValueError) as exc:
            self.timestamp.setText("Ultima rilevazione non aggiornata")
            self.notice(f"Statistiche non disponibili. {exc}", error=True)
            return
        self.status.hide()
        self.snapshot = data
        self.timestamp.setText(f"Misure di simulazione · rilevazione {data.captured}")
        old = self.scroll.takeWidget()
        if old is not None:
            old.deleteLater()
        body = QWidget()
        body.setObjectName("transparent")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 3, 0)
        layout.setSpacing(12)
        tiles = QHBoxLayout()
        for caption, value in data.badges:
            widget, inner = card("")
            inner.addWidget(label(caption, "muted"))
            inner.addWidget(label(value, "statValue"))
            tiles.addWidget(widget, 1)
        layout.addLayout(tiles)
        columns = QGridLayout()
        columns.setSpacing(12)
        columns.setColumnStretch(0, 1)
        columns.setColumnStretch(1, 1)
        for i, block in enumerate((*data.live, *data.trials, *data.engineering)):
            widget, inner = card(block.title)
            origin = label(block.source, "muted")
            origin.setWordWrap(True)
            inner.addWidget(origin)
            fields = QGridLayout()
            fields.setColumnStretch(0, 1)
            fields.setColumnStretch(1, 2)
            for j, (name, value) in enumerate(block.rows):
                key = label(name, "muted")
                key.setWordWrap(True)
                result = label(value)
                result.setWordWrap(True)
                result.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                fields.addWidget(key, j, 0)
                fields.addWidget(result, j, 1)
            inner.addLayout(fields)
            inner.addStretch(1)
            columns.addWidget(widget, i // 2, i % 2)
        layout.addLayout(columns)
        if not data.image.isNull():
            portrait, inner = card("Scena rilevata")
            image = QLabel()
            image.setAlignment(Qt.AlignmentFlag.AlignCenter)
            image.setPixmap(QPixmap.fromImage(data.image).scaled(
                QSize(528, 254), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            ))
            inner.addWidget(image)
            layout.addWidget(portrait)
        joints, joints_layout = card("Stato dei giunti")
        fields = QGridLayout()
        for i, row in enumerate((("Giunto", "Angolo °", "Velocità °/s", "Coppia N·m"), *data.joints)):
            for j, value in enumerate(row):
                fields.addWidget(label(value, "metric" if i == 0 else ""), i, j)
        joints_layout.addLayout(fields)
        layout.addWidget(joints)
        layout.addStretch(1)
        self.scroll.setWidget(body)

    def choose_pdf(self) -> None:
        folder = RUNS / "progetto"
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.notice(f"Cartella del rapporto non disponibile. {exc}", error=True)
            return
        path, _ = QFileDialog.getSaveFileName(self, "Salva il rapporto di progetto",
                                               str(folder / "Microduck-Studio-Rapporto.pdf"), "Documento PDF (*.pdf)")
        if path:
            self.save_pdf(Path(path))

    def save_pdf(self, path: Path) -> None:
        if path.suffix.casefold() != ".pdf":
            path = path.with_suffix(".pdf")
        try:
            self.refresh()
            if self.snapshot is None:
                return
            export_pdf(self.snapshot, path)
        except (OSError, RuntimeError, ValueError) as exc:
            self.notice(f"Esportazione del PDF non riuscita. {exc}", error=True)
            return
        self.last_pdf = path
        self.open_button.setEnabled(True)
        self.notice(f"Rapporto salvato · {path.name}")
        self.open_button.setToolTip(str(path))

    def open_pdf(self) -> None:
        if self.last_pdf is not None and not open_path(self.last_pdf):
            self.notice("Impossibile aprire il file PDF. Controlla che esista ancora.", error=True)
