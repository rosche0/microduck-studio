"""Foreground keyboard and gamepad controls for the Studio viewport."""

from math import hypot

from PySide6.QtCore import QEvent, QObject, QSignalBlocker, Qt, QTimer
from PySide6.QtWidgets import QApplication, QComboBox

from desktop.gamepad import Gamepads
from desktop.widgets import label


KEY = Qt.Key
FORWARD = {KEY.Key_W, KEY.Key_Up}
BACKWARD = {KEY.Key_S, KEY.Key_Down}
LEFT = {KEY.Key_A, KEY.Key_Left}
RIGHT = {KEY.Key_D, KEY.Key_Right}
DRIVE_KEYS = FORWARD | BACKWARD | LEFT | RIGHT | {KEY.Key_Q, KEY.Key_E, KEY.Key_Space}
STOP = (0., 0., 0.)
KEYBOARD_HINT = "WASD o frecce · Q/E gira · Spazio ferma"
GAMEPAD_HINT = "Levetta sinistra sposta · Destra gira · Pulsante in basso ferma"


class DriveControls(QObject):
    def __init__(self, viewport, command) -> None:
        super().__init__(viewport)
        self.viewport = viewport
        self.command = command
        self.mode = QComboBox()
        self.mode.setAccessibleName("Dispositivo di guida")
        for title, source in (("Guida manuale", "manual"), ("Tastiera", "keyboard"), ("Joystick", "gamepad")):
            self.mode.addItem(title, source)
        self.mode.setToolTip("Guida con i campi di velocità, con la tastiera o con un gamepad.")
        self.pad_choice = QComboBox()
        self.pad_choice.setAccessibleName("Gamepad collegato")
        self.pad_choice.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.pad_choice.addItem("Nessun gamepad")
        self.hint = label("", "muted")
        self.hint.setWordWrap(True)
        self.keys: set[int] = set()
        self.last = STOP
        self.foreground = False
        self.visible = False
        self.allowed = False
        self.running = False
        self.centered = False
        self.gamepads: Gamepads | None = None
        self.devices: dict[int, str] = {}
        self.error = ""
        self.poll = QTimer(self)
        self.poll.setInterval(32)
        self.poll.timeout.connect(self.poll_gamepad)
        self.mode.currentIndexChanged.connect(self.change_mode)
        self.pad_choice.currentIndexChanged.connect(self.change_gamepad)
        self.viewport.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        QApplication.instance().installEventFilter(self)
        self.refresh()

    @property
    def source(self) -> str:
        return self.mode.currentData()

    def send(self, command) -> None:
        if self.last != command:
            self.last = command
            self.command(command)

    def release(self) -> None:
        self.keys.clear()
        self.centered = False
        self.send(STOP)

    def change_mode(self) -> None:
        was_idle = self.last == STOP
        self.release()
        if was_idle:
            self.command(STOP)
        if self.source == "gamepad" and self.gamepads is None:
            try:
                self.gamepads = Gamepads()
            except OSError as exc:
                self.error = str(exc)
            else:
                self.error = ""
        if self.source != "gamepad" and self.gamepads is not None:
            self.gamepads.select(None)
        if self.source == "keyboard":
            self.viewport.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.refresh()
        if self.poll.isActive():
            self.poll_gamepad()

    def context(self, *, visible: bool, allowed: bool, running: bool) -> None:
        self.visible, self.allowed, self.running = visible, allowed, running
        self.foreground = self.viewport.window().isActiveWindow()
        if not self.ready():
            self.release()
        self.refresh()

    def ready(self) -> bool:
        return self.foreground and self.visible and self.allowed and self.running

    def refresh(self) -> None:
        joystick = self.visible and self.source == "gamepad"
        self.pad_choice.setVisible(joystick)
        self.pad_choice.setEnabled(bool(self.devices))
        poll = joystick and self.gamepads is not None
        if poll and not self.poll.isActive():
            self.poll.start()
        elif not poll and self.poll.isActive():
            self.poll.stop()
        self.hint.setVisible(self.visible and self.source != "manual")
        if self.source == "keyboard":
            caption = KEYBOARD_HINT if self.viewport.hasFocus() else "Fai clic nella vista 3D per guidare."
        elif self.error:
            caption = self.error
        elif not self.devices:
            caption = "Collega un gamepad USB o Bluetooth."
        elif self.ready() and not self.centered:
            caption = "Rilascia le levette per attivare il gamepad."
        else:
            caption = GAMEPAD_HINT
        has_controls = self.source == "keyboard" or bool(self.devices)
        if self.source != "manual" and not self.allowed:
            caption = "Guida sospesa durante la prova o con coppia disinserita."
        elif has_controls and not self.running:
            caption = f"Premi Avvia. {caption}"
        if self.hint.text() != caption:
            self.hint.setText(caption)

    def eventFilter(self, watched, event) -> bool:
        kind = event.type()
        if kind in (QEvent.Type.WindowActivate, QEvent.Type.WindowDeactivate) and watched is self.viewport.window():
            self.foreground = kind == QEvent.Type.WindowActivate
            if not self.foreground:
                self.release()
            self.refresh()
        if watched is not self.viewport or self.source != "keyboard":
            return False
        if kind in (QEvent.Type.FocusOut, QEvent.Type.FocusIn):
            if kind == QEvent.Type.FocusOut:
                self.release()
            self.refresh()
        if kind not in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease, QEvent.Type.ShortcutOverride):
            return False
        key = event.key()
        if key not in DRIVE_KEYS:
            return False
        event.accept()
        if kind == QEvent.Type.ShortcutOverride or event.isAutoRepeat():
            return True
        if not self.ready() or not self.viewport.hasFocus():
            return True
        if kind == QEvent.Type.KeyRelease:
            self.keys.discard(key)
        elif key == KEY.Key_Space:
            self.release()
        else:
            self.keys.add(key)
        forward = bool(self.keys & FORWARD) - bool(self.keys & BACKWARD)
        lateral = bool(self.keys & LEFT) - bool(self.keys & RIGHT)
        turn = (KEY.Key_Q in self.keys) - (KEY.Key_E in self.keys)
        self.send(self.axes(forward, lateral, turn))
        return True

    @staticmethod
    def axes(forward: float, lateral: float, turn: float) -> tuple[float, float, float]:
        scale = max(1., hypot(forward, lateral))
        speed = .25 - .07 * abs(turn) if forward >= 0 else .15
        yaw = turn * (1. - .6 * min(1., hypot(forward, lateral)))
        return round(speed * forward / scale, 2), round(.08 * lateral / scale, 2), round(yaw, 2)

    def change_gamepad(self) -> None:
        self.release()
        if self.gamepads is not None:
            self.gamepads.select(self.pad_choice.currentData())

    def poll_gamepad(self) -> None:
        gamepads = self.gamepads
        gamepads.update()
        devices = gamepads.devices()
        if devices != self.devices:
            previous = self.pad_choice.currentData()
            self.devices = devices
            with QSignalBlocker(self.pad_choice):
                self.pad_choice.clear()
                for identifier, name in devices.items():
                    self.pad_choice.addItem(name, identifier)
                if previous in devices:
                    self.pad_choice.setCurrentIndex(self.pad_choice.findData(previous))
                elif not devices:
                    self.pad_choice.addItem("Nessun gamepad")
            if previous != self.pad_choice.currentData():
                self.change_gamepad()
        gamepads.select(self.pad_choice.currentData())
        reading = gamepads.read() if self.ready() else None
        if reading is None:
            self.release()
        else:
            forward, lateral, turn, stop = reading
            if stop:
                self.release()
            elif self.centered:
                self.send(self.axes(forward, lateral, turn))
            else:
                self.centered = not any((forward, lateral, turn))
        self.refresh()

    def close(self) -> None:
        QApplication.instance().removeEventFilter(self)
        self.poll.stop()
        if self.gamepads is not None:
            self.gamepads.close()
            self.gamepads = None
