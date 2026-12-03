"""Export an A4 engineering report using Studio's bundled Qt runtime."""

from pathlib import Path

from PySide6.QtCore import QIODevice, QMarginsF, QRectF, QSaveFile, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPageSize, QPainter, QPdfWriter

from desktop.project_stats import Section, Snapshot


WIDTH, HEIGHT = 595.276, 841.89
LEFT, RIGHT = 41, 554
INK = "#172a39"
MUTED = "#496171"
ACCENT = "#126b65"
RULE = "#cddcde"
PAPER = "#f6f9fa"


class ReportPainter:
    def __init__(self, painter: QPainter, snapshot: Snapshot) -> None:
        self.p = painter
        self.snapshot = snapshot

    def font(self, size: int, bold=False) -> QFontMetricsF:
        face = QFont("Segoe UI")
        face.setPixelSize(size)
        face.setBold(bold)
        self.p.setFont(face)
        return QFontMetricsF(face)

    def text(self, x, y, value, *, size=12, color=INK, bold=False) -> None:
        self.font(size, bold)
        self.p.setPen(QColor(color))
        self.p.drawText(QRectF(x, y, WIDTH - x, size + 8),
                        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, value)

    def rule(self, x, y, width) -> None:
        self.p.fillRect(QRectF(x, y, width, .65), QColor(RULE))

    def page(self, index: int, section: str, title: str, description: str) -> None:
        self.p.fillRect(QRectF(0, 0, WIDTH, HEIGHT), QColor("#ffffff"))
        self.p.fillRect(QRectF(0, 0, WIDTH, 9), QColor(ACCENT))
        self.text(LEFT, 33, "MICRODUCK STUDIO", size=12, color=ACCENT, bold=True)
        self.text(380, 33, section.upper(), size=10, color=MUTED, bold=True)
        self.text(LEFT, 58, title, size=34, bold=True)
        self.text(LEFT, 108, description, size=11, color=MUTED)
        self.rule(LEFT, 131, RIGHT - LEFT)
        self.rule(LEFT, 789, RIGHT - LEFT)
        self.text(LEFT, 803, f"Studio {self.snapshot.version}   /   {self.snapshot.captured}", size=10, color=MUTED)
        self.p.setPen(QColor(MUTED))
        self.p.drawText(QRectF(488, 804, 66, 20), Qt.AlignmentFlag.AlignRight, f"{index} / 4")

    def wrapped(self, value: str, width: float, size: int, *, bold=False) -> list[str]:
        metrics = self.font(size, bold)
        lines, part = [], ""
        for token in value.split():
            trial = f"{part} {token}".lstrip()
            if part and metrics.horizontalAdvance(trial) > width:
                lines.append(part)
                part = token
            else:
                part = trial
        lines.append(part)
        return lines

    def section(self, block: Section, x, y, width) -> float:
        self.text(x, y, block.title, size=17, bold=True)
        y += 24
        for line in self.wrapped(block.source, width, 10):
            self.text(x, y, line, size=10, color=MUTED)
            y += 13
        y += 7
        compact = width < 270
        size, line_step, padding = (10, 13, 8) if compact else (11, 15, 11)
        label_w = width * .44
        for i, (name, value) in enumerate(block.rows):
            names = self.wrapped(name, label_w - 13, size)
            values = self.wrapped(value, width - label_w - 11, size, bold=True)
            height = padding + line_step * max(len(names), len(values))
            if i % 2 == 0:
                self.p.fillRect(QRectF(x, y, width, height), QColor(PAPER))
            for j, line in enumerate(names):
                self.text(x + 6, y + 5 + j * line_step, line, size=size, color=MUTED)
            for j, line in enumerate(values):
                self.text(x + label_w, y + 5 + j * line_step, line, size=size, bold=True)
            y += height
        return y + 16

    def first(self) -> None:
        data = self.snapshot
        self.page(1, "Gemello digitale", "Rapporto del gemello", "Misure della simulazione e riferimenti del progetto")
        for i, (title, value) in enumerate(data.badges):
            x = LEFT + i * 130
            self.p.fillRect(QRectF(x, 149, 123, 57), QColor("#e6f1ef"))
            self.text(x + 9, 159, title, size=11, color=MUTED)
            self.text(x + 9, 177, value, size=17, bold=True)
        box = QRectF(LEFT, 223, RIGHT - LEFT, 186)
        self.p.fillRect(box, QColor("#172938"))
        if not data.image.isNull():
            size = data.image.size().scaled(box.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio)
            picture = QRectF(box.center().x() - size.width() / 2, box.center().y() - size.height() / 2,
                             size.width(), size.height())
            self.p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            self.p.drawImage(picture, data.image)
        self.text(LEFT, 416, data.scene, size=10, color=MUTED)
        end = max(self.section(data.live[0], LEFT, 442, 245), self.section(data.live[1], 306, 442, 248))
        if end > 786:
            raise ValueError("Le misure del gemello superano lo spazio disponibile.")

    def trials(self) -> None:
        self.page(2, "Collaudi", "Misure in simulazione", "Risultati già registrati nelle prove di Simula")
        y = 149
        for block in self.snapshot.trials:
            y = self.section(block, LEFT, y, RIGHT - LEFT)
        if y > 784:
            raise ValueError("I collaudi superano lo spazio disponibile.")

    def engineering(self) -> None:
        self.page(3, "Progetto", "Addestra e distinta", "Sessione locale, prove CUDA di riferimento e prezzi rilevati")
        last, performance, release, parts = self.snapshot.engineering
        y = self.section(last, LEFT, 149, RIGHT - LEFT)
        a = self.section(performance, LEFT, y, 246)
        b = self.section(release, 307, y, 247)
        b = self.section(parts, 307, b, 247)
        if max(a, b) > 784:
            raise ValueError("Le statistiche di progetto superano lo spazio disponibile.")

    def joints(self) -> None:
        self.page(4, "Telemetria", "Stato dei giunti", "Angoli, velocità e coppie nella stessa istantanea della pagina 1")
        headers = ("Giunto", "Angolo °", "Velocità °/s", "Coppia N·m")
        columns = (LEFT + 9, 280, 361, 459)
        self.p.fillRect(QRectF(LEFT, 150, RIGHT - LEFT, 29), QColor("#e6f1ef"))
        for x, title in zip(columns, headers, strict=True):
            self.text(x, 158, title, size=11, bold=True)
        y = 179
        for i, row in enumerate(self.snapshot.joints):
            if i % 2 == 0:
                self.p.fillRect(QRectF(LEFT, y, RIGHT - LEFT, 26), QColor(PAPER))
            for j, (x, value) in enumerate(zip(columns, row, strict=True)):
                self.text(x, y + 7, value, size=11, bold=j == 0)
            y += 26
        self.rule(LEFT, y + 24, RIGHT - LEFT)
        self.text(LEFT, y + 39, "Origine dei dati", size=16, bold=True)
        y += 66
        for line in ("Gemello software e simulatore MuJoCo con asset Pollen Robotics.",
                     "Collaudi distribuiti nella cartella documentation/evidence.",
                     "Registri di addestramento nel profilo Studio e distinta in manufacturing/bom-costs.csv."):
            self.text(LEFT, y, line, size=10, color=MUTED)
            y += 19


def export_pdf(snapshot: Snapshot, destination: Path) -> None:
    output = QSaveFile(str(destination))
    if not output.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(output.errorString())
    writer = QPdfWriter(output)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(0, 0, 0, 0))
    writer.setResolution(144)
    writer.setTitle("Microduck Studio - Rapporto di progetto")
    writer.setCreator("Microduck Studio")
    painter = QPainter(writer)
    if not painter.isActive():
        output.cancelWriting()
        raise OSError("Impossibile iniziare a scrivere il PDF.")
    try:
        painter.scale(writer.width() / WIDTH, writer.height() / HEIGHT)
        report = ReportPainter(painter, snapshot)
        for i, draw in enumerate((report.first, report.trials, report.engineering, report.joints)):
            if i and not writer.newPage():
                raise OSError("Impossibile aggiungere una pagina al PDF.")
            draw()
    except Exception:
        painter.end()
        output.cancelWriting()
        raise
    painter.end()
    del writer
    if not output.commit():
        raise OSError(output.errorString())
