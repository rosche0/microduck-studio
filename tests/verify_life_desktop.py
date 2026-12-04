"""Open Vita through Simula and check the same actuated world on screen."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from desktop.main import Studio
from models.paths import RUNS
from simulation.life import Action
from simulation.life_traits import Character
from simulation.policies import CONTROL_HZ


def visual(studio: Studio, out: Path) -> dict:
    studio.group_buttons["Simula"].click()
    studio.page_buttons["Vita"].click()
    view = studio.life_panel
    assert studio.page == "Vita" and view.running and len(view.life.ducks) == 3
    assert all(character.value in view.people.item(i).text() for i, character in enumerate(Character))
    QApplication.processEvents()
    assert view.people.viewport().rect().contains(view.people.visualItemRect(view.people.item(2)))
    assert studio.twin.tick_count == 0
    assert view.life.world.data.time == 0
    for _ in range(3):
        view.advance(view.last + .04)
    assert view.life.world.actors[0].tick_count >= 3
    view.play.click()
    paused = view.life.world.data.time
    view.advance(view.last + .1)
    assert not view.running and view.life.world.data.time == paused
    view.play.click()
    assert view.running

    view.count.setValue(2)
    view.apply_count.click()
    assert len(view.life.ducks) == 2
    view.count.setValue(1)
    view.apply_count.click()
    assert view.people.count() == 1
    for _ in range(240):
        view.step()
    view.refresh_status()
    view.viewport.render(view.life.world.data)
    QTest.qWait(35)
    assert studio.grab().save(str(out / "un-paperotto.png"))
    assert not view.life.events and view.life.world.data.time > 4
    view.cursor.click()
    bounds = view.viewport.picture_rect()
    tracked = []
    for x, y in ((.22, .17), (.81, .73)):
        point = QPointF(bounds.left() + x * bounds.width(), bounds.top() + y * bounds.height()).toPoint()
        QTest.mouseMove(view.viewport, point)
        assert view.viewport.pointer is not None and view.viewport.hasMouseTracking()
        for _ in range(35):
            view.step()
        tracked.append(view.life.ducks[0].gaze.angles.copy())
    assert np.linalg.norm(tracked[1] - tracked[0]) > .15, tracked
    view.cursor.click()
    view.count.setValue(3)
    view.apply_count.click()
    assert len(view.life.ducks) == 3 and view.people.count() == 3
    view.count.setValue(4)
    view.apply_count.click()
    assert len(view.life.ducks) == 4 and view.focus.count() == 5
    assert not view.cursor.isEnabled()
    while not any(event.action == Action.REPLY for event in view.life.events):
        assert view.life.world.data.time < 8, view.events.text()
        view.step()
    view.refresh_status()
    view.viewport.render(view.life.world.data)
    QTest.qWait(35)
    assert "risponde a" in view.events.text() and studio.grab().save(str(out / "quattro-paperotti.png"))
    exchange_time = view.life.world.data.time
    view.focus.setCurrentIndex(view.focus.findData(3))
    assert view.viewport.follow and view.cursor.isEnabled()
    assert view.life.world.trunk == view.life.world.actors[3].trunk
    view.focus.setCurrentIndex(0)
    assert not view.viewport.follow
    studio.resize(1010, 670)
    QTest.qWait(70)
    assert studio.width() == 1010 and studio.height() == 670
    view.viewport.render(view.life.world.data)
    QApplication.processEvents()
    assert view.new_scene.isVisible() and studio.grab().save(str(out / "vita-compatto.png"))
    old_seed = view.life.seed
    view.new_scene.click()
    assert view.life.seed != old_seed and view.life.world.data.time == 0 and not view.life.events
    studio.group_buttons["Simula"].click()
    assert studio.page == "Gemello digitale" and studio.twin.tick_count == 0
    assert studio.gaze_button.isVisible() and studio.mouse_game.isVisible()
    studio.page_buttons["Vita"].click()
    assert len(view.life.ducks) == 4 and view.running
    return {"count_choices": [1, 2, 3, 4], "starts_without_command": True, "pause_checked": True,
            "focus_checked": True, "scene_reset_checked": True, "solo_cursor_checked": True,
            "first_visible_reply_s": round(exchange_time * CONTROL_HZ) / CONTROL_HZ,
            "compact_px": [studio.width(), studio.height()], "renderer": view.viewport.renderer_name}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=RUNS / "life-desktop")
    output = parser.parse_args().out.resolve()
    output.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    studio = Studio()
    try:
        studio.resize(1260, 790)
        studio.show()
        studio.timer.stop()
        studio.frame_timer.stop()
        QTest.qWait(70)
        started = perf_counter()
        result = visual(studio, output)
        result["test_wall_s"] = perf_counter() - started
        (output / "verification.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, indent=2))
    finally:
        studio.close()
        app.processEvents()


if __name__ == "__main__":
    main()
