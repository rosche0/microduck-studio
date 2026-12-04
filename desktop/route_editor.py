"""Vita's route controls and ground picking."""

from pathlib import Path

import mujoco as mj
from PySide6.QtCore import QIODevice, QSaveFile, Qt, Signal
from PySide6.QtWidgets import QComboBox, QFileDialog, QHBoxLayout, QListWidget, QVBoxLayout, QWidget

from desktop.viewport import Viewport
from desktop.widgets import button, label
from models.paths import RUNS
from simulation.route import Kind, Prop, encode, read


class LifeViewport(Viewport):
    drop = Signal(object)

    def __init__(self) -> None:
        super().__init__(width=900, height=600)
        self.placing = False
        self.press_origin = None

    def use_world(self, twin, *, crowded: bool = False) -> None:
        self.buffer_width, self.buffer_height = (720, 480) if crowded else (900, 600)
        super().use(twin, samples=0 if crowded else 4)
        if crowded:
            flags = self.renderer.scene.flags
            flags[mj.mjtRndFlag.mjRND_SHADOW.value] = 0
            flags[mj.mjtRndFlag.mjRND_REFLECTION.value] = 0

    def mousePressEvent(self, event) -> None:
        if self.placing and event.button() == Qt.MouseButton.LeftButton:
            self.press_origin = event.position()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        origin, self.press_origin = self.press_origin, None
        super().mouseReleaseEvent(event)
        if self.placing and origin is not None and (event.position() - origin).manhattanLength() < 8:
            self.drop.emit(self.floor_point(event.position()))


class RouteEditor(QWidget):
    requested = Signal(object)
    problem = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.props: tuple[Prop, ...] = ()
        self.rotation = 0
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        tools = QHBoxLayout()
        self.kind = QComboBox()
        self.kind.setAccessibleName("Oggetto da aggiungere")
        for kind in Kind:
            self.kind.addItem(kind.value, kind)
        tools.addWidget(self.kind, 1)
        self.turn = button("Ruota · 0°", self.rotate)
        tools.addWidget(self.turn)
        root.addLayout(tools)
        tip = label("Scegli un oggetto e fai clic sul pavimento.", "muted")
        tip.setWordWrap(True)
        root.addWidget(tip)
        self.items = QListWidget()
        self.items.setAccessibleName("Oggetti del percorso")
        self.items.setMinimumHeight(57)
        self.items.setMaximumHeight(96)
        self.items.currentRowChanged.connect(lambda index: self.remove.setEnabled(index >= 0))
        root.addWidget(self.items)
        actions = QHBoxLayout()
        actions.addWidget(button("Apri", self.open))
        actions.addWidget(button("Salva", self.save))
        self.remove = button("Rimuovi", self.remove_selected)
        self.remove.setEnabled(False)
        actions.addWidget(self.remove)
        root.addLayout(actions)

    def update_items(self, props: tuple[Prop, ...]) -> None:
        self.props = props
        previous = self.items.currentRow()
        self.items.clear()
        for index, item in enumerate(props, 1):
            self.items.addItem(f"{index}. {item.kind.value}  ·  {item.x:+.2f}, {item.y:+.2f} m")
        self.items.setCurrentRow(min(previous, len(props) - 1))

    def rotate(self) -> None:
        self.rotation = (self.rotation + 90) % 360
        self.turn.setText(f"Ruota · {self.rotation}°")

    def place(self, xy) -> None:
        if xy is None:
            self.problem.emit("Fai clic su un punto visibile del pavimento.")
            return
        x, y = map(float, xy)
        try:
            prop = Prop(Kind(self.kind.currentData()), round(x, 3), round(y, 3), self.rotation)
            self.requested.emit((*self.props, prop))
        except ValueError as exc:
            self.problem.emit(str(exc))

    def remove_selected(self) -> None:
        index = self.items.currentRow()
        if index >= 0:
            self.requested.emit(self.props[:index] + self.props[index + 1:])

    def open(self) -> None:
        location, _ = QFileDialog.getOpenFileName(self, "Apri percorso", str(RUNS / "percorsi"),
                                                   "Percorso Vita (*.json)")
        if location:
            try:
                self.requested.emit(read(Path(location)))
            except (OSError, ValueError, TypeError, KeyError) as exc:
                self.problem.emit(f"Impossibile aprire il percorso. {exc}")

    def save(self) -> None:
        folder = RUNS / "percorsi"
        try:
            folder.mkdir(parents=True, exist_ok=True)
            location, _ = QFileDialog.getSaveFileName(self, "Salva percorso", str(folder / "Percorso Vita.json"),
                                                      "Percorso Vita (*.json)")
            if not location:
                return
            destination = Path(location)
            if destination.suffix.casefold() != ".json":
                destination = destination.with_suffix(".json")
            output = QSaveFile(str(destination))
            payload = encode(self.props)
            if not output.open(QIODevice.OpenModeFlag.WriteOnly):
                raise OSError(output.errorString())
            if output.write(payload) != len(payload):
                output.cancelWriting()
                raise OSError(output.errorString())
            if not output.commit():
                raise OSError(output.errorString())
        except OSError as exc:
            self.problem.emit(f"Impossibile salvare il percorso. {exc}")
