"""Time the Studio mosaic with poses recorded by a genuine PPO session."""

import argparse
import json
from itertools import islice
from pathlib import Path
from time import perf_counter

import numpy as np
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest

from desktop.training_view import TrainingView
from tests.verify_workspace import image_has_content
from training.pose_stream import FRAME_PREFIX, PoseBatch, decode_frame


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--offset", type=int, default=80)
    parser.add_argument("--frames", type=int, default=60)
    parser.add_argument("--expect-renderer", default="")
    parser.add_argument("--worlds", type=int, choices=(4, 32, 64, 128), default=4)
    args = parser.parse_args()
    if args.offset < 0 or args.frames < 3:
        parser.error("Choose a nonnegative offset and at least three measured frames.")

    with args.log.open(encoding="utf-8-sig", errors="replace") as log:
        packets = (decode_frame(json.loads(line.removeprefix(FRAME_PREFIX))) for line in log
                   if line.startswith(FRAME_PREFIX))
        frames = list(islice(packets, args.offset, args.offset + 5 + args.frames))
    assert len(frames) == 5 + args.frames
    assert all((len(frame) if isinstance(frame, PoseBatch) else len(frame["samples"])) >= args.worlds
               for frame in frames)

    app = QApplication([])
    view = TrainingView("becco", parallel=True)
    view.resize(870, 630)
    view.show()
    measurements = []
    try:
        for frame in frames:
            start = perf_counter()
            step = frame.step if isinstance(frame, PoseBatch) else frame["step"]
            view.present_live(frame, args.worlds, None, force=True)
            while view.last_step != step:
                assert perf_counter() - start < 3, view.caption.text()
                app.processEvents()
                if view.last_step != step:
                    QTest.qWait(1)
            measurements.append((perf_counter() - start) * 1000)
        measurements = measurements[5:]
        assert view.grid_frames_shown == len(frames) and view.twin.tick_count == 0
        assert len(view.grid.images) == args.worlds and all(map(image_has_content, view.grid.images))
        assert len({image.constBits().tobytes() for image in view.grid.images}) == args.worlds
        renderer = view.viewport.renderer_name
        assert args.expect_renderer.casefold() in renderer.casefold(), renderer
        image = view.grid.images[0]
        first_step = frames[5].step if isinstance(frames[5], PoseBatch) else frames[5]["step"]
        report = {"renderer": renderer, "source_log": str(args.log), "worlds": args.worlds,
                  "first_step": first_step, "last_step": view.last_step, "frames": len(measurements),
                  "buffer_px_per_world": [image.width(), image.height()],
                  "p50_ms": float(np.percentile(measurements, 50)),
                  "p95_ms": float(np.percentile(measurements, 95)), "max_ms": max(measurements)}
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report), flush=True)
    finally:
        view.viewport.close_renderer()
        view.close()


if __name__ == "__main__":
    main()
