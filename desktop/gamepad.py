"""Use the pinned SDL joystick runtime for mapped Windows controllers."""

import ctypes as c
from math import hypot
import sys

from models.sources import SOURCES


RUNTIME = SOURCES / "SDL3" / "SDL3.dll"
SDL_INIT_GAMEPAD = 0x00002000
LEFT_X, LEFT_Y, RIGHT_X = 0, 1, 2
SOUTH, UP, DOWN, LEFT, RIGHT = 0, 11, 12, 13, 14
DEAD_ZONE = .16


def scaled_stick(x: float, y: float = 0) -> tuple[float, float]:
    length = hypot(x, y)
    if length <= DEAD_ZONE:
        return 0., 0.
    amount = (min(length, 1.) - DEAD_ZONE) / (1. - DEAD_ZONE)
    return x * amount / length, y * amount / length


def bind(dll, name, result, *arguments):
    function = getattr(dll, f"SDL_{name}")
    function.restype = result
    function.argtypes = arguments
    return function


class Gamepads:
    def __init__(self) -> None:
        if sys.platform != "win32" or not RUNTIME.is_file():
            raise OSError("Il supporto joystick di Studio è disponibile nel setup Windows.")
        dll = c.CDLL(str(RUNTIME))
        integer, handle, identifier = c.c_int, c.c_void_p, c.c_uint32
        self.error = bind(dll, "GetError", c.c_char_p)
        initialize = bind(dll, "InitSubSystem", c.c_bool, identifier)
        self.quit = bind(dll, "QuitSubSystem", None, identifier)
        self.update = bind(dll, "UpdateGamepads", None)
        self.list_ids = bind(dll, "GetGamepads", c.POINTER(identifier), c.POINTER(integer))
        self.free = bind(dll, "free", None, handle)
        self.name = bind(dll, "GetGamepadNameForID", c.c_char_p, identifier)
        self.open = bind(dll, "OpenGamepad", handle, identifier)
        self.close_handle = bind(dll, "CloseGamepad", None, handle)
        self.connected = bind(dll, "GamepadConnected", c.c_bool, handle)
        self.axis = bind(dll, "GetGamepadAxis", c.c_int16, handle, integer)
        self.button = bind(dll, "GetGamepadButton", c.c_bool, handle, integer)
        events = bind(dll, "SetGamepadEventsEnabled", None, c.c_bool)
        if not initialize(SDL_INIT_GAMEPAD):
            raise OSError(self.error().decode("utf-8", errors="replace"))
        events(False)
        self.handle = None
        self.selected = None

    def devices(self) -> dict[int, str]:
        count = c.c_int()
        ids = self.list_ids(c.byref(count))
        if not ids:
            return {}
        try:
            devices = {}
            for identifier in ids[:count.value]:
                name = self.name(identifier) or b"Gamepad"
                devices[identifier] = name.decode("utf-8", errors="replace")
            return devices
        finally:
            self.free(ids)

    def select(self, gamepad_id: int | None) -> None:
        if self.handle and self.selected == gamepad_id and self.connected(self.handle):
            return
        if self.handle:
            self.close_handle(self.handle)
        self.handle = self.open(gamepad_id) if gamepad_id is not None else None
        self.selected = gamepad_id if self.handle else None

    def read(self) -> tuple[float, float, float, bool] | None:
        pad = self.handle
        if not pad or not self.connected(pad):
            return None
        lateral, forward = scaled_stick(self.axis(pad, LEFT_X) / 32768, self.axis(pad, LEFT_Y) / 32768)
        turn, _ = scaled_stick(self.axis(pad, RIGHT_X) / 32768)
        left, right, up, down = (self.button(pad, btn) for btn in (LEFT, RIGHT, UP, DOWN))
        if any((left, right, up, down)):
            lateral, forward = right - left, down - up
        return -forward, -lateral, -turn, self.button(pad, SOUTH)

    def close(self) -> None:
        self.select(None)
        self.quit(SDL_INIT_GAMEPAD)
