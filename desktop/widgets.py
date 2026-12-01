"""Small views for live data, constrained controls and sensor frames."""

from collections import deque

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QDoubleSpinBox, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget


def label(text="", name="") -> QLabel:
    widget = QLabel(text)
    if name:
        widget.setObjectName(name)
    return widget


def button(text, handler, *, primary=False) -> QPushButton:
    widget = QPushButton(text)
    if primary:
        widget.setObjectName("primary")
    widget.clicked.connect(handler)
    return widget


def decimal(minimum, maximum, step, unit="", digits=2) -> QDoubleSpinBox:
    widget = QDoubleSpinBox()
    widget.setDecimals(digits)
    widget.setRange(minimum, maximum)
    widget.setSingleStep(step)
    widget.setSuffix(unit)
    widget.setKeyboardTracking(False)
    return widget


def card(title: str) -> tuple[QFrame, QVBoxLayout]:
    widget = QFrame()
    widget.setObjectName("card")
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(15, 14, 15, 14)
    layout.setSpacing(9)
    if title:
        layout.addWidget(label(title, "section"))
    return widget, layout


class Plot(QWidget):
    def __init__(self, title: str, unit: str, color: str, limits: tuple[float, float], *,
                 time_unit: str = "s", span: float = 8.0):
        super().__init__()
        self.title, self.unit, self.color = title, unit, QColor(color)
        self.limits = limits
        self.time_unit, self.span = time_unit, span
        self.samples: deque[tuple[float, float]] = deque(maxlen=400)
        self.setMinimumHeight(155)

    def append(self, t, value) -> None:
        self.samples.append((t, value))
        self.update()

    def show_series(self, samples: list[tuple[float, float]]) -> None:
        # Keep the first and last measurement visible during a long session.
        stride = max(1, (len(samples) + 398) // 399)
        self.samples.clear()
        self.samples.extend(samples[:-1:stride])
        self.samples.append(samples[-1])
        self.span = max(20.0, samples[-1][0])
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#111a24"))
        painter.setPen(QColor("#cfd8e3"))
        painter.drawText(14, 24, self.title)
        plot = QRectF(63, 39, self.width() - 81, self.height() - 64)
        samples = list(self.samples)
        if not samples or plot.width() <= 0:
            return
        y_values = [value for _, value in samples]
        low, high = min(self.limits[0], *y_values), max(self.limits[1], *y_values)
        right = samples[-1][0]
        left = max(0, right - self.span)
        right = max(right, self.span)
        for fraction in (0, 0.5, 1):
            y = plot.top() + plot.height() * fraction
            painter.setPen(QPen(QColor("#263747"), 1))
            painter.drawLine(QPointF(plot.left(), y), QPointF(plot.right(), y))
            painter.setPen(QColor("#91a3b6"))
            painter.drawText(6, round(y + 4), f"{high - (high-low)*fraction:.2f} {self.unit}")
        painter.setPen(QColor("#91a3b6"))
        painter.drawText(round(plot.left()), round(plot.bottom() + 17), f"{left:g} {self.time_unit}")
        painter.drawText(round(plot.right() - 43), round(plot.bottom() + 17), f"{right:g} {self.time_unit}")
        path = QPainterPath()
        for t, value in samples:
            if t < left:
                continue
            x = plot.left() + plot.width() * (t - left) / (right - left)
            y = plot.bottom() - plot.height() * (value - low) / (high - low)
            if path.elementCount() == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        painter.setPen(QPen(self.color, 2.0))
        painter.drawPath(path)
        if len(samples) == 1:
            point = path.currentPosition()
            painter.setBrush(self.color)
            painter.drawEllipse(point, 2.0, 2.0)


class DepthGrid(QWidget):
    def __init__(self):
        super().__init__()
        self.distances: list[int] = []
        self.status: list[int] = []
        self.setMinimumSize(254, 250)

    def show_zones(self, distances, status) -> None:
        self.distances, self.status = distances, status
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#111a24"))
        size = min(self.width(), self.height()) / 8.0
        ox, oy = (self.width() - size*8)/2, (self.height() - size*8)/2
        for i, (distance, status) in enumerate(zip(self.distances, self.status)):
            row, col = divmod(i, 8)
            tile = QRectF(ox + col*size + 1, oy + row*size + 1, size-2, size-2)
            strength = 1 - min(1.0, distance/4000)
            color = QColor.fromHsvF(0.52 - 0.13*strength, 0.65, 0.25 + 0.67*strength)
            painter.fillRect(tile, color if status == 5 else QColor("#223141"))
            painter.setPen(QColor("#eff7fc"))
            if size > 35:
                painter.drawText(tile, Qt.AlignmentFlag.AlignCenter, f"{distance:d}" if status == 5 else "·")
