"""Verify course editing and a crowd beyond the earlier limit through Studio."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from desktop.main import Studio
from models.paths import RUNS
from simulation.life import Action, Life
from simulation.route import Kind, Prop
from tests.verify_controls import with_dialog
from tests.verify_mouse_play import await_condition


def pixel(view, position) -> QPointF:
    camera = view.renderer.scene.camera[0]
    world = np.r_[position, 0.] if len(position) == 2 else np.asarray(position)
    displacement = world - camera.pos
    depth = camera.forward @ displacement
    right = np.cross(camera.forward, camera.up)
    half_height = (camera.frustum_top - camera.frustum_bottom) / 2
    half_width = half_height * view.buffer_width / view.buffer_height
    u = (camera.frustum_near * (right @ displacement) / depth - camera.frustum_center) / half_width
    v = (camera.frustum_near * (camera.up @ displacement) / depth
         - (camera.frustum_top + camera.frustum_bottom) / 2) / half_height
    bounds = view.picture_rect()
    return QPointF(bounds.center().x() + u * bounds.width() / 2, bounds.center().y() - v * bounds.height() / 2)


def verify(studio: Studio, out: Path, crowd_size: int) -> dict:
    studio.group_buttons["Simula"].click()
    studio.page_buttons["Vita"].click()
    panel = studio.life_panel
    panel.count.setValue(1)
    panel.apply_count.click()
    panel.edit.click()
    assert panel.editor.isVisible() and not panel.running
    view = panel.viewport
    for kind, location in ((Kind.BALL, (.32, .09)), (Kind.RAMP, (-.44, .17)), (Kind.BLOCK, (.49, -.32))):
        editor = panel.editor
        editor.kind.setCurrentIndex(editor.kind.findText(kind.value))
        if kind == Kind.RAMP:
            editor.turn.click()
        pointer = pixel(view, location).toPoint()
        np.testing.assert_allclose(view.floor_point(QPointF(pointer)), location, atol=.008)
        QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=pointer)
        assert panel.life.world.props[-1].kind is kind and not panel.running, panel.message.text()
    course = panel.life.world.props
    assert len(course) == 3 and course[1].rotation == 90
    assert abs(panel.life.world.model.body("prop_0_ball").mass[0] - .015) < 1e-8
    assert panel.life.world.model.geom("prop_1_up").id != panel.life.world.model.geom("prop_1_down").id
    QTest.qWait(40)
    assert studio.grab().save(str(out / "editor-percorso.png"))

    path = out / "Percorso Vita.json"
    path.unlink(missing_ok=True)
    with_dialog(panel.editor.save, path)
    assert path.is_file()
    panel.editor.items.setCurrentRow(2)
    panel.editor.remove.click()
    assert len(panel.life.world.props) == 2
    with_dialog(panel.editor.open, path)
    assert panel.life.world.props == course
    assert len(panel.life.ducks) == 1
    panel.edit.click()
    assert panel.running and not panel.editor.isVisible()
    while not panel.life.object_events:
        assert panel.life.world.data.time < 8, panel.life.ducks[0].action
        panel.step()
    event = panel.life.object_events[-1]
    assert event.kind is Kind.BALL and event.displaced_m > .015 and event.force_n > .2
    panel.refresh_status()
    view.render(panel.life.world.data)
    QTest.qWait(45)
    assert "spinge la palla" in panel.events.text() and studio.grab().save(str(out / "palla-spinta.png"))

    request_at = perf_counter()
    count_field = panel.count.lineEdit()
    count_field.setFocus()
    count_field.selectAll()
    QTest.keyClicks(count_field, str(crowd_size))
    panel.apply_count.click()
    assert panel.pending is not None and not panel.new_scene.isEnabled()
    assert not studio.close() and studio.isVisible()
    await_condition(lambda: panel.pending is None, timeout=180)
    assert panel.new_scene.isEnabled()
    assert len(panel.life.ducks) == crowd_size and panel.life.world.model.nu == 15 * crowd_size, panel.message.text()
    assert panel.life.world.props == course and panel.people.count() == crowd_size
    assert panel.focus.count() == crowd_size + 1 and panel.count.maximum() > crowd_size
    build_s = perf_counter() - request_at
    started = perf_counter()
    for _ in range(75):
        panel.step()
    sim_s = panel.life.world.data.time
    wall_s = perf_counter() - started
    assert 1.49 < sim_s < 1.51 and all(d.twin.tick_count == 75 for d in panel.life.ducks)
    panel.refresh_status()
    view.render(panel.life.world.data)
    QTest.qWait(50)
    assert all(view.picture_rect().contains(pixel(view, actor.eye_position())) for actor in panel.life.world.actors)
    assert studio.grab().save(str(out / f"{crowd_size}-paperotti.png"))
    panel.focus.setCurrentIndex(panel.focus.findData(crowd_size - 1))
    assert panel.viewport.follow and panel.life.world.trunk == panel.life.world.actors[-1].trunk
    return {"props_loaded": len(course), "layout_preserved": True,
            "ball_push_m": event.displaced_m, "ball_contact_n": event.force_n,
            "paperotti": crowd_size, "actuators": panel.life.world.model.nu, "count_change_wall_s": build_s,
            "crowd_measured_sim_s": sim_s, "crowd_measured_wall_s": wall_s,
            "renderer": view.renderer_name}


def terrain_trials() -> dict:
    results = {}
    for kind, location, exit_x in ((Kind.RAMP, (.52, .06), .78), (Kind.STEP, (.43, .06), .61)):
        life = Life(1, props=(Prop(kind, *location),))
        peak_z = 0.
        limit = 750
        while life.ducks[0].position[0] < exit_x or not life.object_events:
            assert life.world.actors[0].tick_count < limit, kind
            life.step()
            actor = life.world.actors[0]
            peak_z = max(peak_z, float(actor.data.xpos[actor.trunk, 2]))
        event = life.object_events[0]
        assert event.kind is kind and peak_z > .125 and event.force_n > .2
        results[kind.value] = {"exit_x_m": float(life.ducks[0].position[0]), "peak_trunk_m": peak_z,
                               "contact_n": event.force_n, "elapsed_sim_s": life.world.data.time}

    life = Life(1, props=(Prop(Kind.BLOCK, .30, .04), Prop(Kind.BALL, .62, .06)))
    sidestep = block_peak = 0.
    detour = False
    while not life.object_events:
        assert life.world.actors[0].tick_count < 750
        life.step()
        sidestep = max(sidestep, abs(float(life.ducks[0].position[1]) - .04))
        block_peak = max(block_peak, life.world.prop_contacts().get((0, 0), 0.))
        detour |= life.ducks[0].action is Action.DETOUR
    event = life.object_events[-1]
    assert detour and event.kind is Kind.BALL and event.displaced_m > .015 and sidestep > .14
    results[Kind.BLOCK.value] = {"lateral_detour_m": sidestep, "block_contact_peak_n": block_peak,
                                 "ball_displaced_m": event.displaced_m, "elapsed_sim_s": life.world.data.time}
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=RUNS / "life-route")
    parser.add_argument("--paperotti", type=int, default=32, help="Numero di paperotti nella prova di gruppo.")
    args = parser.parse_args()
    if args.paperotti <= 8:
        parser.error("La prova di preparazione in background richiede almeno 9 paperotti.")
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=True)
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs)
    app = QApplication([])
    studio = Studio()
    try:
        studio.resize(1300, 820)
        studio.show()
        studio.timer.stop()
        studio.frame_timer.stop()
        QTest.qWait(70)
        report = verify(studio, output, args.paperotti)
    finally:
        studio.close()
        app.processEvents()
    report["terrain_trials"] = terrain_trials()
    (output / "verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
