"""Stop a local PPO session only after its runner has saved the checkpoint."""

import os
from pathlib import Path


STOPPED_PREFIX = "[Studio] Arresto dopo il salvataggio: "
CHECKPOINT_PREFIX = "[Studio] Checkpoint salvato: "
TASK_MARKER = "studio-task.txt"


class StopAfterSave(Exception):
    pass


def attach_checkpoint_stop(runner):
    configured = os.getenv("MICRODUCK_STOP_FILE")
    marker = Path(configured) if configured else None
    task = os.getenv("MICRODUCK_TASK")
    save, learn = runner.save, runner.learn

    def save_then_check(path, *args, **kwargs):
        destination = Path(path)
        pending = destination.with_suffix(".pt.partial")
        try:
            result = save(str(pending), *args, **kwargs)
            pending.replace(destination)
        finally:
            pending.unlink(missing_ok=True)
        if task:
            destination.with_name(TASK_MARKER).write_text(task + "\n", encoding="utf-8")
        print(CHECKPOINT_PREFIX + destination.name, flush=True)
        if marker is not None and marker.is_file():
            raise StopAfterSave(destination.name)
        return result

    def learn_until_saved(*args, **kwargs):
        try:
            return learn(*args, **kwargs)
        except StopAfterSave as exc:
            if runner.logger.writer is not None:
                runner.logger.stop_logging_writer()
            print(STOPPED_PREFIX + str(exc), flush=True)

    runner.save = save_then_check
    runner.learn = learn_until_saved
    return runner
