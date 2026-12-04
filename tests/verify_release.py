"""Reproduce the Windows release checks and summarize their measured evidence."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter

from models.sources import ROOT


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True, encoding="utf-8").strip()


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fixtures", type=Path, default=Path("runs/assistant-fixtures"))
    cli.add_argument("--full-platform", action="store_true", help="Run the real local FreeCAD and WSL2 jobs.")
    cli.add_argument("--isaaclab", action="store_true", help="Include the real local Isaac Lab Newton run.")
    cli.add_argument("--stop-training", action="store_true", help="Verify graceful PPO checkpoint stops.")
    cli.add_argument("--audio-device", action="store_true", help="Exercise Windows microphone and speaker.")
    cli.add_argument("--all-objectives", action="store_true", help="Train the other four Pollen tasks from the UI.")
    cli.add_argument("--require-clean", action="store_true")
    args = cli.parse_args()
    if args.require_clean and git("status", "--porcelain"):
        raise SystemExit("Collegare un checkout pulito prima del collaudo di rilascio.")
    fixtures = str(args.fixtures.resolve())
    audio = ["--audio-device"] if args.audio_device else []
    platform = ["--cad", "--runtime", "--training", "--electronics"] if args.full_platform else []
    if args.isaaclab:
        platform.append("--isaaclab")
    if args.stop_training:
        platform.append("--stop-training")
    if args.all_objectives:
        platform.append("--all-objectives")
    checks = [
        ("models.sources", "--verify"), ("pytest", "-q"),
        ("mechanical.verify_home",), ("simulation.verify",), ("simulation.robustness",),
        ("training.compare_official",), ("simulation.verify_gait",), ("simulation.verify_maneuvers",),
        ("simulation.verify_pick",), ("simulation.verify_lift",), ("simulation.verify_push",),
        ("simulation.verify_getup",), ("simulation.verify_course",),
        ("ai.verify_assistant", "--fixtures", fixtures, *audio),
        ("tests.verify_desktop",), ("tests.verify_product",), ("tests.verify_course_desktop",), ("tests.verify_lift_desktop",),
        ("tests.verify_assistant_desktop", "--fixtures", fixtures, *audio),
        ("tests.verify_emotions_desktop",), ("tests.verify_motions_desktop",),
        ("tests.verify_mouse_play",), ("tests.verify_terrain_desktop",),
        ("tests.verify_gaze_desktop",), ("tests.verify_life",), ("tests.verify_life_desktop",),
        ("tests.verify_vita_traits",),
        ("tests.verify_route_desktop",),
        ("tests.verify_project_desktop",), ("tests.verify_drive_desktop",),
        ("tests.verify_controls", "--fixtures", fixtures), ("tests.verify_workspace", *platform), ("manufacturing.bom",),
    ]
    if args.audio_device:
        checks.extend((("tests.verify_sim_audio",), ("tests.verify_vita_audio",)))
    report = {"revision": git("rev-parse", "HEAD"), "engineering_platform": args.full_platform, "isaaclab": args.isaaclab,
              "host_audio": args.audio_device, "checks": []}
    out = ROOT / "runs" / "release" / "verification.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    for module, *flags in checks:
        print(f"== {module}", flush=True)
        start = perf_counter()
        job = subprocess.run([sys.executable, "-u", "-m", module, *flags], cwd=ROOT, check=False)
        report["checks"].append({"module": module, "returncode": job.returncode,
                                 "wall_s": perf_counter() - start})
        out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        if job.returncode:
            raise SystemExit(job.returncode)
    baseline = json.loads((ROOT / "runs/reference/reference.json").read_text(encoding="utf-8"))
    report["pollen_reference_gates"] = baseline["gates"]
    report["clean_after"] = not git("status", "--porcelain")
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if args.require_clean and not report["clean_after"]:
        raise SystemExit("Il collaudo ha modificato file tracciati.")
    print(f"{len(checks)} passaggi eseguiti. Esiti del riferimento Pollen e revisioni in {out}")


if __name__ == "__main__":
    main()
