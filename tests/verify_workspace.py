"""Verify the Robotics Studio pages and their real engineering jobs."""

import argparse
import json
import os
from pathlib import Path
from time import perf_counter

import numpy as np
import onnxruntime as ort
from PySide6.QtWidgets import QApplication

from desktop.main import PAGES, Studio
from desktop.pages import ISAAC_TASK, VELSTAND_TASK
from manufacturing.bom import SOURCE
from models.paths import RUNS
from models.sources import digest
from simulation.policies import LOCAL_WALK
from tests.verify_desktop import poll
from training.profiles import OBJECTIVES


def await_job(app, panel, limit: float = 65) -> None:
    deadline = perf_counter() + limit
    while panel.busy and perf_counter() < deadline:
        poll(app, 0.1)
    assert panel.result == 0 and not panel.busy, panel.log.toPlainText()


def image_has_content(image) -> bool:
    if image.isNull():
        return False
    pixels = {image.pixel(image.width() * col // 6, image.height() * row // 6) & 0xFFFFFF
              for col in range(1, 6) for row in range(1, 6)}
    return len(pixels) > 1


def await_replay(app, replay) -> None:
    deadline = perf_counter() + 8
    while min(view.frames_shown for view in replay.views.values()) < 3 and perf_counter() < deadline:
        poll(app, 0.1)
    assert replay.isVisible() and all(view.frames_shown >= 3 and image_has_content(view.viewport.image)
                                     for view in replay.views.values())


def training_trial(app, studio, out: Path) -> dict:
    training = studio.training
    before = {path for path in training.runs().rglob("model_2.pt")}
    studio.navigate("Addestramento")
    configured = training.envs.value(), training.iterations.value()
    training.smoke_button.click()
    assert (training.requested_envs, training.requested_iterations) == (32, 3)
    assert (training.envs.value(), training.iterations.value()) == configured
    deadline = perf_counter() + 150
    live_picture = False
    while not training.start_button.isEnabled() and perf_counter() < deadline:
        poll(app, 0.15)
        if not live_picture and not training.start_button.isEnabled() and training.live_view.frames_shown >= 2:
            live_picture = studio.grab().save(str(out / "training-live.png"))
    log = training.log.toPlainText()
    (out / "ppo.log").write_text(log, encoding="utf-8")
    assert training.status.text() == "Verifica GPU completata", log
    live = {"gpu": training.progress.gpu, "frames_received": training.progress.frames_received,
            "frames_rendered": training.live_view.frames_shown,
            "grid_frames_rendered": training.live_view.grid_frames_shown,
            "first_world_last_step": training.live_view.last_step,
            "max_joint_delta_rad": training.live_view.max_joint_delta,
            "iterations": list(training.progress.iterations.values())}
    assert live_picture and live["frames_rendered"] >= 3 and live["max_joint_delta_rad"] > 0.01, live
    assert live["grid_frames_rendered"] >= 3 and all(map(image_has_content, training.live_view.grid.images))
    frame = training.progress.frame
    assert len(frame) == 32 and len({tuple(frame.sample(i)["joints"].values()) for i in range(32)}) == 32
    assert "RTX 4050" in live["gpu"] and len(live["iterations"]) == 3 and live["iterations"][-1]["steps"] == 768
    assert training.live_view.twin.tick_count == 0
    generated = set(training.runs().rglob("model_2.pt")) - before
    checkpoint = max(generated, key=lambda path: path.stat().st_mtime)
    assert training.last_checkpoint == checkpoint and training.first_checkpoint.name == "model_0.pt"
    assert training.compare_button.isEnabled()
    training.compare_button.click()
    deadline = perf_counter() + 240
    while not training.start_button.isEnabled() and perf_counter() < deadline:
        poll(app, 0.12)
    comparison_log = training.log.toPlainText()
    (out / "onnx-comparison.log").write_text(comparison_log, encoding="utf-8")
    assert training.status.text() == "Confronto checkpoint completato", comparison_log
    comparison = json.loads(training.comparison[2].read_text(encoding="utf-8"))
    assert comparison["sha256"] != comparison["baseline"]["sha256"]
    replay = training.comparison_popup
    await_replay(app, replay)
    assert replay.grab().save(str(out / "training-comparison.png"))
    replay.pause_button.click()
    paused_at = replay.index
    poll(app, 0.1)
    assert replay.index == paused_at
    replay.condition.setCurrentIndex(1)
    assert replay.index == 1 and "0.25" in replay.condition.currentText()
    replay.close()
    studio.group_buttons["Risultati"].click()
    assert studio.page == "Risultati" and studio.results.select_report(training.comparison[2])
    assert studio.results.play_button.isEnabled() and studio.results.metrics.count() == 2
    old_cards = [studio.results.metrics.itemAt(index).widget() for index in range(studio.results.metrics.count())]
    studio.results.refresh()
    assert all(card.isHidden() for card in old_cards) and studio.results.metrics.count() == 2
    poll(app, 0.1)
    assert studio.grab().save(str(out / "results.png"))
    studio.results.play_button.click()
    await_replay(app, training.comparison_popup)
    training.comparison_popup.close()
    model = training.comparison[1]
    weights = model.read_bytes()
    try:
        model.write_bytes(weights + b"\x00")
        studio.results.preview_button.click()
        assert studio.page == "Risultati" and "diverso dal modello misurato" in studio.results.status.text()
    finally:
        model.write_bytes(weights)
    studio.results.preview_button.click()
    assert studio.page == "Controllo" and studio.twin.gait == LOCAL_WALK
    studio.step_button.click()
    assert studio.twin.state()["policy"] == LOCAL_WALK
    assert studio.use_training_policy(None) and studio.twin.gait == studio.reference_bank.walk
    studio.group_buttons["Addestra"].click()
    assert studio.page == "Addestramento"
    (out / "ppo-live.json").write_text(json.dumps(live, indent=2) + "\n", encoding="utf-8")
    training.iterations.setValue(3)
    training.train(checkpoint)
    deadline = perf_counter() + 150
    while not training.start_button.isEnabled() and perf_counter() < deadline:
        poll(app, 0.15)
    log = training.log.toPlainText()
    (out / "ppo-resume.log").write_text(log, encoding="utf-8")
    assert training.status.text() == "Addestramento completato", log
    training.export_checkpoint(checkpoint)
    deadline = perf_counter() + 90
    while not training.start_button.isEnabled() and perf_counter() < deadline:
        poll(app, 0.15)
    log = training.log.toPlainText()
    (out / "onnx-export.log").write_text(log, encoding="utf-8")
    assert training.status.text() == "Esportazione ONNX completata", log
    candidate = training.export_path
    assert candidate is not None and candidate.is_file()
    session = ort.InferenceSession(str(candidate), providers=["CPUExecutionProvider"])
    inputs = session.get_inputs()[0]
    action = session.run(None, {inputs.name: studio.twin.observation()[None, :]})[0]
    assert action.shape == (1, 14) and np.isfinite(action).all()
    assert training.evaluate_last_button.isEnabled()
    training.evaluate_last_button.click()
    deadline = perf_counter() + 120
    while not training.start_button.isEnabled() and perf_counter() < deadline:
        poll(app, 0.1)
    evaluation_log = training.log.toPlainText()
    (out / "onnx-evaluation.log").write_text(evaluation_log, encoding="utf-8")
    assert training.status.text() == "Valutazione ONNX completata", evaluation_log
    assert training.preview_button.isEnabled()
    sha = digest(candidate.read_bytes())
    evidence = RUNS / "policy-evaluation" / sha[:12] / "result.json"
    evaluation = json.loads(evidence.read_text(encoding="utf-8"))
    assert evaluation["sha256"] == sha and len(evaluation["trials"]) == 2
    assert digest(evidence.with_name(candidate.name).read_bytes()) == sha
    studio.group_buttons["Risultati"].click()
    assert studio.results.select_report(evidence) and studio.results.play_button.isEnabled()
    studio.results.play_button.click()
    await_replay(app, training.comparison_popup)
    training.comparison_popup.close()
    studio.group_buttons["Addestra"].click()
    training.preview_button.click()
    assert studio.page == "Controllo" and studio.twin.gait == LOCAL_WALK and not studio.running
    studio.step_button.click()
    assert studio.twin.tick_count == 1 and studio.twin.state()["policy"] == LOCAL_WALK
    studio.navigate("Addestramento")
    training.restore_button.click()
    assert studio.twin.gait == studio.reference_bank.walk and studio.twin.tick_count == 0
    return {"checkpoint": checkpoint.name, "onnx_shape": list(action.shape), "resume": True,
            "single_evaluation_replayed": True,
            "candidate_tested_and_restored": True, "model_sha256": sha, "evaluation": evaluation["trials"],
            "live": live, "first_vs_last": [{key: value for key, value in trial.items() if key != "poses"}
                                            for trial in comparison["trials"]]}


def warm_start_trial(app, studio, out: Path) -> dict:
    studio.navigate("Addestramento")
    training = studio.training
    training.iterations.setValue(10)
    training.auto_compare.setChecked(False)
    assert training.pollen_start.isEnabled() and training.pollen_start.isChecked()
    training.start_button.click()
    deadline = perf_counter() + 150
    graph_captured = False
    while not training.start_button.isEnabled() and perf_counter() < deadline:
        poll(app, 0.12)
        if not graph_captured and not training.start_button.isEnabled() and len(training.chart.plot.samples) >= 3:
            assert training.live_view.frames_shown >= 3
            assert all(map(image_has_content, training.live_view.grid.images))
            graph_captured = studio.grab().save(str(out / "training-live-reward.png"))
    assert training.status.text() == "Addestramento completato", training.log.toPlainText()
    log = training.job_log.read_text(encoding="utf-8")
    assert "loading --init-checkpoint hf://pollen-robotics/microduck-training@" in log, log[:1000]
    assert graph_captured and training.last_checkpoint.name == "model_9.pt"
    assert len(training.progress.iterations) == 10 and training.compare_button.isEnabled()
    return {"iterations": list(training.progress.iterations.values()),
            "frames_rendered": training.live_view.frames_shown, "checkpoint": training.last_checkpoint.name}


def isaaclab_trial(app, studio, out: Path) -> dict:
    studio.navigate("Addestramento")
    training = studio.training
    training.tasks.setCurrentIndex(training.tasks.findData(ISAAC_TASK))
    training.envs.setValue(16)
    training.iterations.setValue(3)
    assert training.pollen_start.isEnabled() and training.pollen_start.isChecked()
    training.auto_compare.setChecked(True)
    training.start_button.click()
    deadline = perf_counter() + 450
    captured = False
    frames_in_grid = 0
    while not training.start_button.isEnabled() and perf_counter() < deadline:
        poll(app, 0.12)
        frames_in_grid = max(frames_in_grid, training.live_view.grid_frames_shown)
        if not captured and training.operation == "PPO" and frames_in_grid >= 3:
            assert all(map(image_has_content, training.live_view.grid.images))
            captured = studio.grab().save(str(out / "isaaclab-grid-live.png"))
            training.preview_layout.setCurrentIndex(training.preview_layout.findData("focus"))
            training.environment_choice.setCurrentIndex(training.environment_choice.findData(2))
            poll(app, 0.12)
            assert training.live_view.last_environment == 3
            assert image_has_content(training.live_view.viewport.image)
            assert studio.grab().save(str(out / "isaaclab-live.png"))
            training.preview_layout.setCurrentIndex(training.preview_layout.findData("grid"))
    log = training.log.toPlainText()
    (out / "isaaclab-training.log").write_text(log, encoding="utf-8")
    assert training.status.text() == "Valutazione salvata" and studio.page == "Risultati", log
    iterations = list(training.progress.iterations.values())
    assert captured and "RTX 4050" in training.progress.gpu and training.progress.frames_received >= 3
    assert len(iterations) == 3 and iterations[-1]["steps"] == 16 * 24 * 3
    assert training.first_checkpoint.name == "reference.pt" and training.last_checkpoint.name == "model_3752.pt"
    assert digest(training.first_checkpoint.read_bytes()) == "702c01bd02aeda1d7869390342e00298193e7071d475f3776e0a6eedfc5c8209"
    assert studio.results.record.currentData() == str(training.comparison[2].resolve())
    session_file = training.comparison[2].with_name("session.json")
    assert len(json.loads(session_file.read_text(encoding="utf-8"))["iterations"]) == len(iterations)
    assert studio.results.chart.isVisible() and len(studio.results.chart.iterations) == len(iterations)
    studio.results.play_button.click()
    replay = training.comparison_popup
    await_replay(app, replay)
    assert replay.grab().save(str(out / "isaaclab-comparison.png"))
    replay.close()
    comparison = json.loads(training.comparison[2].read_text(encoding="utf-8"))
    assert comparison["sha256"] != comparison["baseline"]["sha256"]
    return {"gpu": training.progress.gpu, "iterations": iterations, "frames": training.progress.frames_received,
            "viewable_environments": len(training.progress.frame), "grid_frames": frames_in_grid,
            "initial_checkpoint": training.first_checkpoint.name, "exported_checkpoint": training.last_checkpoint.name,
            "comparison": [{k: v for k, v in row.items() if k != "poses"} for row in comparison["trials"]]}


def stop_training_trial(app, studio, out: Path, task: str) -> dict:
    studio.navigate("Addestramento")
    training = studio.training
    training.tasks.setCurrentIndex(training.tasks.findData(task))
    training.envs.setValue(16 if task == ISAAC_TASK else 32)
    training.iterations.setValue(50)
    training.auto_compare.setChecked(True)
    training.start_button.click()
    deadline = perf_counter() + 180
    while len(training.progress.iterations) < 2 and perf_counter() < deadline:
        assert not training.start_button.isEnabled(), training.log.toPlainText()
        poll(app, 0.1)
    assert training.stop_button.isEnabled()
    training.stop_button.click()
    assert training.status.text().startswith("Arresto richiesto")
    while not training.start_button.isEnabled() and perf_counter() < deadline:
        poll(app, 0.1)
    assert training.status.text().startswith("Sessione interrotta"), training.log.toPlainText()
    assert training.last_checkpoint.is_file() and training.last_checkpoint.name == training.progress.stopped_checkpoint
    count = len(training.progress.iterations)
    assert 2 <= count < 50
    engine = "newton" if task == ISAAC_TASK else "pollen"
    assert studio.grab().save(str(out / f"{engine}-stopped.png"))
    return {"iterations_before_stop": count, "checkpoint": training.last_checkpoint.name,
            "checkpoint_bytes": training.last_checkpoint.stat().st_size}


def remaining_objectives(app, studio, out: Path) -> dict:
    training = studio.training
    studio.navigate("Addestramento")
    results = {}
    for task, objective in OBJECTIVES.items():
        if task in {VELSTAND_TASK, ISAAC_TASK}:
            continue
        training.tasks.setCurrentIndex(training.tasks.findData(task))
        assert training.objective_hint.text() == objective.description and not training.auto_compare.isEnabled()
        training.envs.setValue(32)
        training.iterations.setValue(3)
        training.start_button.click()
        deadline = perf_counter() + 150
        while not training.start_button.isEnabled() and perf_counter() < deadline:
            poll(app, 0.1)
        log = training.log.toPlainText()
        (out / f"{objective.key}-training.log").write_text(log, encoding="utf-8")
        assert training.status.text() == "Addestramento completato", log
        rows = list(training.progress.iterations.values())
        assert len(rows) == 3 and rows[-1]["steps"] == 768 and "RTX 4050" in training.progress.gpu
        assert training.live_view.frames_shown >= 2 and training.last_checkpoint.is_file()
        results[objective.key] = {"steps": rows[-1]["steps"], "gpu": training.progress.gpu,
                                  "poses": training.progress.frames_received, "checkpoint": training.last_checkpoint.name}
    training.export_last_button.click()
    deadline = perf_counter() + 90
    while not training.start_button.isEnabled() and perf_counter() < deadline:
        poll(app, 0.1)
    assert training.export_path.is_file() and not training.evaluate_last_button.isEnabled(), training.status.text()
    results["groundpick"]["onnx_exported"] = True
    return results


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=Path("runs/workspace"))
    cli.add_argument("--cad", action="store_true")
    cli.add_argument("--runtime", action="store_true")
    cli.add_argument("--training", action="store_true")
    cli.add_argument("--isaaclab", action="store_true")
    cli.add_argument("--stop-training", action="store_true")
    cli.add_argument("--all-objectives", action="store_true")
    cli.add_argument("--electronics", action="store_true")
    args = cli.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    os.environ["MICRODUCK_ASSISTANT_DATA"] = str(out / "assistant-data")
    app = QApplication([])
    studio = Studio()
    try:
        studio.show()
        app.processEvents()
        assert studio.page == "Panoramica" and studio.overview.values["Quota HOME"].text() == "250.000 mm"
        assert not studio.overview.preview.pixmap().isNull()
        studio.grab().save(str(out / "overview.png"))
        studio.overview.control.click()
        assert studio.page == "Gemello digitale" and studio.group_buttons["Simula"].isChecked()
        studio.group_buttons["Progetto"].click()
        studio.page_buttons["Elettronica"].click()
        assert studio.page == "Elettronica" and studio.page_buttons["Elettronica"].isChecked()
        for name, (index, _) in PAGES.items():
            studio.navigate(name)
            assert studio.stack.currentIndex() == index and studio.title.text() == name
        studio.navigate("Ambiente")
        world = studio.environment
        nominal = float(studio.twin.model.geom("left_foot_collision").friction[0])
        world.voltage.setValue(6.7)
        world.sag.setValue(0.13)
        world.delay.setValue(2)
        world.sliding.setValue(0.8)
        world.backlash.setChecked(True)
        world.apply_button.click()
        assert studio.twin.voltage == 6.7 and studio.twin.sag == 0.13
        assert studio.twin.delay_ticks == 2 and studio.twin.encoder_backlash
        applied = float(studio.twin.model.geom("left_foot_collision").friction[0])
        assert np.isclose(applied, 0.8 * nominal)
        assert studio.twin.data.time == 0.0
        studio.grab().save(str(out / "environment.png"))
        world.voltage.setValue(7.4)
        world.sag.setValue(0.1)
        world.delay.setValue(0)
        world.sliding.setValue(1.0)
        world.backlash.setChecked(False)
        world.apply_button.click()

        studio.navigate("Componenti")
        studio.parts.search.setText("XL330")
        found = [i for i in range(studio.parts.table.rowCount()) if not studio.parts.table.isRowHidden(i)]
        assert len(found) == 1
        studio.parts.table.setCurrentCell(found[0], 1)
        assert studio.parts.source_button.isEnabled() and "603,00 €" == studio.parts.table.item(found[0], 4).text()
        csv_export = out / "distinta-export.csv"
        studio.parts.export_to(csv_export)
        assert csv_export.read_bytes() == SOURCE.read_bytes()
        studio.parts.search.clear()
        studio.grab().save(str(out / "parts.png"))

        studio.navigate("Diagnostica")
        studio.diagnostics.run_button.click()
        await_job(app, studio.diagnostics, limit=180)
        diagnostic = studio.diagnostics.log.toPlainText()
        assert "250.000 mm" in diagnostic and "0.2517 m/s" in diagnostic, diagnostic
        (out / "diagnostics.log").write_text(diagnostic, encoding="utf-8")
        studio.grab().save(str(out / "diagnostics.png"))
        report = {"sections": list(PAGES), "filtered_XL330_rows": len(found),
                  "environment": {"voltage": 6.7, "delay_ticks": 2, "sole_friction_before": nominal,
                                  "sole_friction_after": applied}, "diagnostics": "completed"}
        if args.cad:
            studio.navigate("Produzione")
            studio.manufacturing.export(out / "cad")
            await_job(app, studio.manufacturing, limit=180)
            heights = []
            solids = 0
            for path in sorted((out / "cad").glob("*/verifica-cad.json")):
                body = json.loads(path.read_text(encoding="utf-8"))
                height = body["bounds_mm"][1][2] - body["bounds_mm"][0][2]
                heights.append(height)
                solids += len(body["step_roundtrip"])
            assert len(heights) == 2 and np.allclose(heights, [250, 250], atol=0.001)
            assert solids == 5
            report["freecad_home_heights_mm"] = heights
            report["step_roundtrips"] = solids
        if args.runtime:
            studio.navigate("Runtime")
            studio.runtime_panel.runtime_button.click()
            await_job(app, studio.runtime_panel, limit=115)
            runtime = studio.runtime_panel.log.toPlainText()
            assert "50.0" in runtime and "real time" in runtime, runtime
            (out / "runtime.log").write_text(runtime, encoding="utf-8")
            report["wsl_runtime"] = "completed"
        if args.training:
            report["training"] = training_trial(app, studio, out)
            report["training"]["warm_start"] = warm_start_trial(app, studio, out)
        if args.isaaclab:
            report["isaaclab"] = isaaclab_trial(app, studio, out)
        if args.stop_training:
            tasks = (VELSTAND_TASK, ISAAC_TASK) if args.isaaclab else (VELSTAND_TASK,)
            report["training_stop"] = {task: stop_training_trial(app, studio, out, task) for task in tasks}
        if args.all_objectives:
            report["additional_objectives"] = remaining_objectives(app, studio, out)
        if args.electronics:
            studio.navigate("Elettronica")
            panel = studio.electronics
            panel.verify_button.click()
            await_job(app, panel)
            schema = sorted((panel.report_dir / "schema").glob("*.svg"))
            board = panel.report_dir / "pcb-d1.svg"
            assert schema and board.is_file()
            assert all("<svg" in path.read_text(encoding="utf-8")[:700] for path in [*schema, board])
            assert (panel.report_dir / "erc-d1.json").is_file() and (panel.report_dir / "drc-d1.json").is_file()
            assert (panel.report_dir / "stall.log").is_file()
            report["electronics"] = {"schematic_svg_pages": len(schema), "pcb_svg": True}
        (out / "studio.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Robotics Studio verificato. {len(PAGES)} sezioni. Report {out / 'studio.json'}")
    finally:
        studio.close()


if __name__ == "__main__":
    main()
