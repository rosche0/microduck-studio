"""Verify long PPO, saved weights and restart from the native Addestra controls."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile

from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from desktop.main import Studio
from models.paths import RUNS
from training.profiles import BENCHMARK_ENVS, ISAAC_TASK, OBJECTIVES, STEPS_PER_ENV, VELSTAND_TASK


def await_condition(panel, condition, timeout: int) -> None:
    deadline = perf_counter() + timeout
    while not condition():
        assert perf_counter() < deadline, panel.log.toPlainText()[-3000:]
        QTest.qWait(80)


def archive(panel) -> dict:
    result = json.loads(panel.run_report.read_text(encoding="utf-8"))
    assert "RTX 4050" in result["gpu"] and result["profile"] == "lunga", result
    return result


def checkpoint(panel) -> dict:
    path = panel.last_checkpoint
    assert path is not None and path.is_file()
    with ZipFile(path) as file:
        assert any(name.endswith("/data.pkl") for name in file.namelist())
        assert sum("/data/" in name for name in file.namelist()) > 10
    return {"name": path.name, "bytes": path.stat().st_size, "sha256": sha256(path.read_bytes()).hexdigest()}


def show_studio(task: str) -> Studio:
    studio = Studio()
    studio.resize(1450, 850)
    studio.show()
    studio.group_buttons["Addestra"].click()
    panel = studio.training
    panel.tasks.setCurrentIndex(panel.tasks.findData(task))
    panel.profiles.setCurrentIndex(panel.profiles.findData("lunga"))
    panel.pollen_start.setChecked(False)
    panel.auto_compare.setChecked(False)
    QTest.qWait(180)
    return studio


def verify(task: str, out: Path) -> dict:
    studio = show_studio(task)
    try:
        panel = studio.training
        assert panel.envs.value() == BENCHMARK_ENVS and panel.iterations.value() == 2000
        assert panel.save_interval.value() == 50 and "RTX 4050" in panel.profile_hint.text()
        panel.start_button.click()
        await_condition(panel, lambda: len(panel.progress.iterations) >= 2 or panel.start_button.isEnabled(), 150)
        assert not panel.start_button.isEnabled(), panel.log.toPlainText()[-3000:]
        assert panel.progress_bar.maximum() == 2000 and panel.progress_bar.value() >= 2
        assert panel.live_view.frames_shown >= 2 and panel.progress.frames_received >= 2
        assert panel.disk_checkpoint == "model_0.pt" and panel.checkpoint_label.isVisible()
        assert studio.grab().save(str(out / "diretta.png"))
        panel.stop_button.click()
        assert panel.status.text().startswith("Arresto richiesto")
        await_condition(panel, panel.start_button.isEnabled, 430)
        assert panel.status.text().startswith("Sessione interrotta"), panel.log.toPlainText()[-3000:]
        stopped_file = checkpoint(panel)
        origin = panel.last_checkpoint
        assert stopped_file["name"] == "model_50.pt" and panel.disk_checkpoint == stopped_file["name"]
        stopped = archive(panel)
        assert len(stopped["iterations"]) == 51 and stopped["state"] == "stopped"
        assert stopped["iterations"][-1]["steps"] == 51 * BENCHMARK_ENVS * STEPS_PER_ENV
        assert studio.grab().save(str(out / "checkpoint.png"))
    finally:
        studio.close()

    studio = show_studio(task)
    try:
        panel = studio.training
        assert panel.resume_last_button.isVisible() and panel.get_resume_checkpoint(task) == origin
        panel.iterations.setValue(6)
        panel.save_interval.setValue(3)
        panel.resume_last_button.click()
        await_condition(panel, panel.start_button.isEnabled, 175)
        assert panel.status.text() == "Addestramento completato", panel.log.toPlainText()[-3000:]
        resumed_file = checkpoint(panel)
        resumed = archive(panel)
        first = resumed["iterations"][0]
        final = resumed["iterations"][-1]
        assert first["iteration"] in {50, 51} and final["iteration"] == first["iteration"] + 5, resumed
        assert final["steps"] == 6 * BENCHMARK_ENVS * STEPS_PER_ENV, resumed
        assert resumed["resumed_from"] == str(origin) and resumed_file["sha256"] != stopped_file["sha256"]
        assert "RTX 4050" in panel.progress.gpu and panel.disk_checkpoint == resumed_file["name"]
        assert "Checkpoint salvato" in panel.log.toPlainText() and "@microduck.pose" not in panel.log.toPlainText()
        assert studio.grab().save(str(out / "ripresa.png"))
        return {
            "task": task, "gpu": stopped["gpu"], "environments": BENCHMARK_ENVS, "planned_iterations": 2000,
            "stopped_iterations": len(stopped["iterations"]), "stopped_steps": stopped["iterations"][-1]["steps"],
            "stopped_seconds": stopped["elapsed_s"], "stopped_checkpoint": stopped_file,
            "resumed_after_reopening": True, "resumed_iterations": len(resumed["iterations"]),
            "resumed_steps": final["steps"], "resumed_first_iteration": first["iteration"],
            "resumed_final_iteration": final["iteration"], "resumed_checkpoint": resumed_file,
            "resumed_seconds": resumed["elapsed_s"], "pose_frames_received_after_resume": panel.progress.frames_received,
        }
    finally:
        studio.close()


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=RUNS / "training-long")
    cli.add_argument("--newton", action="store_true")
    args = cli.parse_args()
    task = ISAAC_TASK if args.newton else VELSTAND_TASK
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    result = verify(task, out)
    (out / "long-training.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    app.processEvents()
    print(f"{OBJECTIVES[task].title} · {result['stopped_iterations']} aggiornamenti, ripresa verificata.")


if __name__ == "__main__":
    main()
