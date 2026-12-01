"""Compare VelStand v8 and v10 with identical MuJoCo settings and commands."""

import argparse
import json
from pathlib import Path

import onnxruntime as ort

from models.sources import SOURCES, fetch, store_checked, valid_file, verify
from simulation.policies import PolicyBank
from simulation.twin import Twin
from simulation.verify import locomotion


REVISION_V8 = "665ae4eb20bfe13bca1ef4ea6d4bb6b4a096e448"
DIGEST_V8 = "2fc7f8ee6acd7d0d3f66a99927b5d5a56589aeed02ec714de329b252d5ccf492"
URL_V8 = f"https://huggingface.co/pollen-robotics/microduck-policies/resolve/{REVISION_V8}/velstand.onnx"
COMMANDS = {
    "idle": (0.0, 0.0, 0.0),
    "forward_015": (0.15, 0.0, 0.0),
    "forward_025": (0.25, 0.0, 0.0),
    "turn": (0.0, 0.0, 1.0),
}


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=Path("runs/reference/velstand-v8-v10.json"))
    args = cli.parse_args()
    verify()
    alternate = SOURCES / "comparison/v8/velstand.onnx"
    if not valid_file(alternate, DIGEST_V8):
        store_checked(alternate, fetch(URL_V8), DIGEST_V8)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    bank = PolicyBank()
    reference = bank.session(bank.walk)
    v8 = ort.InferenceSession(str(alternate), sess_options=options, providers=["CPUExecutionProvider"])
    report = {}
    for label, session in (("v10", reference), ("v8", v8)):
        bank.sessions[bank.walk] = session
        twin = Twin(bank=bank, forward_tracking=False)
        report[label] = {name: locomotion(twin, command, None, name) for name, command in COMMANDS.items()}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(args.out.resolve())


if __name__ == "__main__":
    main()
