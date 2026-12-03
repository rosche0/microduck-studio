"""Exercise keyboard events and an SDL virtual gamepad in actual Studio simulation."""

import argparse
import ctypes as c
import json
from math import degrees, pi
from pathlib import Path
from time import perf_counter

import numpy as np
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from desktop.drive import STOP
from desktop.gamepad import bind, RUNTIME
from desktop.main import Studio
from models.paths import RUNS
from tests.verify_mouse_play import await_condition, duck_pixel


KEY = Qt.Key


class VirtualDescription(c.Structure):
    _fields_ = [
        ("version", c.c_uint32), ("type", c.c_uint16), ("padding", c.c_uint16),
        ("vendor_id", c.c_uint16), ("product_id", c.c_uint16),
        ("naxes", c.c_uint16), ("nbuttons", c.c_uint16), ("nballs", c.c_uint16),
        ("nhats", c.c_uint16), ("ntouchpads", c.c_uint16), ("nsensors", c.c_uint16),
        ("padding2", c.c_uint16 * 2), ("button_mask", c.c_uint32), ("axis_mask", c.c_uint32),
        ("name", c.c_char_p), ("touchpads", c.c_void_p), ("sensors", c.c_void_p),
        ("userdata", c.c_void_p), ("update", c.c_void_p), ("player_index", c.c_void_p),
        ("rumble", c.c_void_p), ("rumble_triggers", c.c_void_p), ("led", c.c_void_p),
        ("effect", c.c_void_p), ("sensors_enabled", c.c_void_p), ("cleanup", c.c_void_p),
    ]


class VirtualPad:
    def __init__(self) -> None:
        dll = c.CDLL(str(RUNTIME))
        attach = bind(dll, "AttachVirtualJoystick", c.c_uint32, c.POINTER(VirtualDescription))
        self.detach = bind(dll, "DetachVirtualJoystick", c.c_bool, c.c_uint32)
        open_joystick = bind(dll, "OpenJoystick", c.c_void_p, c.c_uint32)
        self.close_joystick = bind(dll, "CloseJoystick", None, c.c_void_p)
        self.axis = bind(dll, "SetJoystickVirtualAxis", c.c_bool, c.c_void_p, c.c_int, c.c_int16)
        self.button = bind(dll, "SetJoystickVirtualButton", c.c_bool, c.c_void_p, c.c_int, c.c_bool)
        description = VirtualDescription()
        description.version = c.sizeof(description)
        assert description.version == 136
        description.type = 1  # SDL_JOYSTICK_TYPE_GAMEPAD
        description.naxes, description.nbuttons = 6, 15
        description.axis_mask, description.button_mask = 0x3f, 0x7fff
        description.name = b"Gamepad virtuale SDL"
        self.identifier = attach(c.byref(description))
        assert self.identifier
        self.handle = open_joystick(self.identifier)
        assert self.handle

    def set_axis(self, axis: int, value: int) -> None:
        assert self.axis(self.handle, axis, value)

    def close(self) -> None:
        if self.handle:
            self.close_joystick(self.handle)
            assert self.detach(self.identifier)
            self.handle = None


def position(studio: Studio) -> np.ndarray:
    return studio.twin.data.xpos[studio.twin.trunk, :2].copy()


def turn_delta(studio: Studio, started: float) -> float:
    return (studio.twin.state()["yaw_rad"] - started + pi) % (2 * pi) - pi


def tick_for(studio: Studio, duration: float) -> None:
    target = studio.twin.data.time + duration
    await_condition(lambda: studio.twin.data.time >= target, timeout=2 + 3 * duration)


def request(studio: Studio, expected) -> None:
    np.testing.assert_allclose(studio.twin.twist, expected, atol=1e-8)


def keyboard(studio: Studio, out: Path) -> dict:
    view = studio.viewport
    mode = studio.drive.mode
    mode.setCurrentIndex(mode.findData("keyboard"))
    assert not studio.walk_button.isEnabled() and "Avvia" in studio.drive.hint.text()
    studio.play_button.click()
    assert view.hasFocus()
    tick_for(studio, 1.4)
    home = position(studio)
    QTest.keyPress(view, KEY.Key_W)
    request(studio, (.25, 0, 0))
    tick_for(studio, .9)
    studio.mouse_game.setChecked(True)
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=duck_pixel(view))
    assert studio.emotions.status.text() == "Contento · carezza"
    started = studio.twin.data.time
    angles, upright = [], []
    while studio.twin.data.time - started < 1.1:
        mouth = studio.twin.data.joint("mouth").qpos[0]
        angles.append(degrees(float(mouth)))
        upright.append(studio.twin.state()["upright"])
        QTest.qWait(16)
    assert np.ptp(angles) > 10 and min(upright) > .95
    assert studio.grab().save(str(out / "tastiera-in-marcia.png"))
    distance = float(position(studio)[0] - home[0])
    assert distance > .40
    QTest.keyRelease(view, KEY.Key_W)
    request(studio, STOP)
    tick_for(studio, .75)

    old_yaw = studio.twin.state()["yaw_rad"]
    QTest.keyPress(view, KEY.Key_E)
    request(studio, (0, 0, -1))
    tick_for(studio, 1.05)
    yaw = turn_delta(studio, old_yaw)
    assert yaw < -.48
    QTest.keyRelease(view, KEY.Key_E)
    tick_for(studio, .75)
    old_yaw = studio.twin.state()["yaw_rad"]
    left = np.array([-np.sin(old_yaw), np.cos(old_yaw)])
    base = position(studio)
    QTest.keyPress(view, KEY.Key_Left)
    request(studio, (0, .08, 0))
    tick_for(studio, 1.35)
    lateral = float(np.dot(position(studio) - base, left))
    assert lateral > .04
    QTest.keyRelease(view, KEY.Key_Left)
    request(studio, STOP)

    QTest.keyPress(view, KEY.Key_Up)
    studio.head_yaw.setFocus()
    request(studio, STOP)
    assert not view.hasFocus()
    QTest.keyRelease(view, KEY.Key_Up)
    view.setFocus()
    QTest.keyPress(view, KEY.Key_S)
    request(studio, (-.15, 0, 0))
    QTest.keyClick(view, KEY.Key_Space)
    request(studio, STOP)
    QTest.keyRelease(view, KEY.Key_S)
    QTest.keyPress(view, KEY.Key_Up)
    studio.play_button.click()
    request(studio, STOP)
    QTest.keyRelease(view, KEY.Key_Up)
    studio.play_button.click()
    QTest.keyPress(view, KEY.Key_Up)
    request(studio, (.25, 0, 0))
    other = QLabel("Altra finestra")
    other.show()
    other.activateWindow()
    await_condition(lambda: not studio.isActiveWindow())
    request(studio, STOP)
    other.close()
    studio.activateWindow()
    await_condition(studio.isActiveWindow)
    QTest.keyRelease(view, KEY.Key_Up)
    view.setFocus()
    QTest.keyPress(view, KEY.Key_Up)
    studio.group_buttons["Progetto"].click()
    request(studio, STOP)
    QTest.keyRelease(view, KEY.Key_Up)
    studio.group_buttons["Simula"].click()
    studio.push_button.click()
    trial = studio.motion_trial
    assert trial is not None
    QTest.keyPress(view, KEY.Key_Up)
    request(studio, STOP)
    assert studio.motion_trial is trial
    QTest.keyRelease(view, KEY.Key_Up)
    studio.reset()
    studio.cut_torque()
    QTest.keyClick(view, KEY.Key_Up)
    request(studio, STOP)
    studio.reset()
    return {"forward_m": distance, "turn_deg": degrees(yaw), "strafe_m": lateral,
            "pet_while_walking_mouth_range_deg": float(np.ptp(angles)), "min_upright_during_pet": min(upright),
            "stop_key": True, "stop_on_focus_loss": True, "stop_on_window_deactivation": True,
            "stop_on_pause": True, "stop_on_navigation": True, "trials_and_torque_protected": True}


def gamepad(studio: Studio, out: Path) -> dict:
    drive = studio.drive
    drive.mode.setCurrentIndex(drive.mode.findData("gamepad"))
    assert drive.gamepads is not None, drive.hint.text()
    existing = list(drive.devices.values())
    pad = VirtualPad()
    try:
        await_condition(lambda: drive.pad_choice.findData(pad.identifier) >= 0)
        drive.pad_choice.setCurrentIndex(drive.pad_choice.findData(pad.identifier))
        # A stick held before launch must be centered before issuing any command.
        pad.set_axis(1, -32768)
        studio.play_button.click()
        tick_for(studio, .35)
        request(studio, STOP)
        pad.set_axis(1, 0)
        await_condition(lambda: drive.centered)
        tick_for(studio, 1.2)
        pad.set_axis(1, 2500)
        tick_for(studio, .16)
        request(studio, STOP)
        base = position(studio)
        pad.set_axis(1, -32768)
        await_condition(lambda: studio.twin.twist[0] == .25)
        tick_for(studio, 2.0)
        distance = float(position(studio)[0] - base[0])
        assert distance > .40
        studio.resize(1010, 670)
        QTest.qWait(120)
        viewport_bottom = studio.viewport.mapTo(studio, QPoint(0, studio.viewport.height())).y()
        assert studio.width() == 1010 and viewport_bottom <= drive.mode.mapTo(studio, QPoint()).y()
        assert drive.pad_choice.isVisible() and studio.grab().save(str(out / "joystick-in-marcia.png"))
        pad.set_axis(1, 0)
        await_condition(lambda: drive.last == STOP)
        tick_for(studio, .65)
        old_yaw = studio.twin.state()["yaw_rad"]
        pad.set_axis(2, 32767)
        await_condition(lambda: studio.twin.twist[2] == -1.)
        tick_for(studio, .85)
        yaw = turn_delta(studio, old_yaw)
        assert yaw < -.32
        assert pad.button(pad.handle, 0, True)
        await_condition(lambda: drive.last == STOP)
        assert not drive.centered
        assert pad.button(pad.handle, 0, False)
        pad.set_axis(2, 0)
        await_condition(lambda: drive.centered)
        pad.set_axis(1, -32768)
        await_condition(lambda: studio.twin.twist[0] == .25)
        detached = perf_counter()
        pad.close()
        await_condition(lambda: drive.last == STOP and pad.identifier not in drive.devices, timeout=1)
        return {"physical_devices_visible": existing, "test_device": "SDL virtual gamepad",
                "forward_m": distance, "turn_deg": degrees(yaw), "dead_zone_verified": True,
                "center_required_after_start_and_stop": True, "stop_button": True,
                "disconnect_stop_ms": (perf_counter() - detached) * 1000}
    finally:
        pad.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=RUNS / "drive")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    studio = Studio()
    try:
        studio.resize(1220, 810)
        studio.show()
        studio.activateWindow()
        studio.group_buttons["Simula"].click()
        await_condition(studio.isActiveWindow)
        report = {"renderer": studio.viewport.renderer_name, "keyboard": keyboard(studio, out),
                  "gamepad": gamepad(studio, out)}
        (out / "verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2))
    finally:
        studio.close()
        app.processEvents()


if __name__ == "__main__":
    main()
