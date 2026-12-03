"""Drive the actual terrain from Simula and sample the foot contacts."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from PySide6.QtCore import QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from desktop.main import Studio
from models.paths import RUNS
from simulation.terrain_layout import ICE_FRICTION, LANE_Y_M, PLATFORM_M, STAIR_COUNT, TERRAIN_SCENE


def walk_lane(studio: Studio, lane: str, goal: float, out: Path) -> dict:
    studio.terrain_start.setCurrentIndex(studio.terrain_start.findData(lane))
    twin = studio.twin
    expected_y = {"scale": LANE_Y_M, "rampe": -LANE_Y_M, "scivoloso": 0}[lane]
    np.testing.assert_allclose(twin.data.xpos[twin.trunk, 1], expected_y, atol=.0005)
    studio.play_button.click()
    settle_limit = perf_counter() + 8
    while twin.data.time < 1.4:
        assert studio.running and perf_counter() < settle_limit
        QTest.qWait(8)
    home = twin.data.xpos[twin.trunk].copy()
    feet = {twin.model.geom(f"{side}_foot_collision").id for side in ("left", "right")}
    ground = {i: twin.model.geom(i).name for i in range(twin.model.ngeom)
              if twin.model.geom_bodyid[i] == 0}
    measured = {}
    positions = []
    attitudes = []
    physics_step = twin.step

    def observe(*args, **kwargs):
        physics_step(*args, **kwargs)
        positions.append(twin.data.xpos[twin.trunk].copy())
        attitudes.append(float(twin.data.xmat[twin.trunk, 8]))
        for contact in twin.data.contact:
            floor = contact.geom2 if contact.geom1 in feet else contact.geom1 if contact.geom2 in feet else -1
            if floor in ground:
                measured.setdefault(ground[floor], set()).add(round(float(contact.friction[0]), 6))

    twin.step = observe
    studio.walk_button.click()
    deadline = perf_counter() + 22
    image = out / f"{lane}.png"
    try:
        while twin.data.xpos[twin.trunk, 0] < goal:
            assert twin.data.time < 13 and perf_counter() < deadline, (lane, twin.state())
            QTest.qWait(16)
            if twin.data.xpos[twin.trunk, 0] > .93 and not image.exists():
                assert studio.grab().save(str(image))
        studio.play_button.click()
    finally:
        twin.step = physics_step
    result = {"distance_m": float(positions[-1][0] - home[0]), "elapsed_sim_s": len(positions) / 50,
              "max_height_gain_m": max(float(p[2] - home[2]) for p in positions), "min_upright": min(attitudes),
              "foot_contact_mu": {name: sorted(values) for name, values in sorted(measured.items())}}
    assert result["min_upright"] > .94
    if lane == "scale":
        assert all(f"terreno_gradino_{i + 1}" in measured for i in range(STAIR_COUNT))
        assert "terreno_rampa_discesa_scale" in measured and result["max_height_gain_m"] > PLATFORM_M
    elif lane == "rampe":
        assert {"terreno_rampa_salita", "terreno_pedana_rampe", "terreno_rampa_discesa_rampe"} <= measured.keys()
        assert result["max_height_gain_m"] > PLATFORM_M
    else:
        assert measured["terreno_ghiaccio"] == {ICE_FRICTION}
        assert measured["floor"] == {1.0}
    return result


def verify(studio: Studio, out: Path) -> dict:
    studio.resize(1430, 850)
    studio.show()
    studio.group_buttons["Simula"].click()
    studio.scene_box.setCurrentIndex(studio.scene_box.findData(TERRAIN_SCENE))
    QTest.qWait(180)
    assert studio.twin.scene_name == TERRAIN_SCENE and studio.beak.isVisible()
    assert studio.mouse_game.isEnabled() and studio.terrain_start.isVisible()
    assert studio.terrain_overview.isChecked() and not studio.viewport.follow
    assert studio.grab().save(str(out / "vista-terreno.png"))
    studio.terrain_overview.click()
    assert studio.viewport.follow
    rows = {lane: walk_lane(studio, lane, goal, out)
            for lane, goal in (("scale", 2.06), ("rampe", 2.06), ("scivoloso", 1.85))}
    studio.scene_box.setCurrentIndex(studio.scene_box.findData("becco"))
    assert not studio.terrain_controls.isVisible() and studio.push_button.isEnabled()
    studio.scene_box.setCurrentIndex(studio.scene_box.findData(TERRAIN_SCENE))
    studio.resize(1010, 670)
    QTest.qWait(100)
    viewport_bottom = studio.viewport.mapTo(studio, QPoint(0, studio.viewport.height())).y()
    assert studio.width() == 1010 and viewport_bottom <= studio.mouse_game.mapTo(studio, QPoint(0, 0)).y()
    assert studio.grab().save(str(out / "terreno-compatto.png"))
    return {"renderer": studio.viewport.renderer_name, "default_walk_command_mps": .25, "routes": rows}


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=RUNS / "terrain")
    out = cli.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    studio = Studio()
    try:
        report = verify(studio, out)
        (out / "verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2))
    finally:
        studio.close()
        app.processEvents()


if __name__ == "__main__":
    main()
