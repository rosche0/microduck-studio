"""Stop a local PPO session only after its runner has saved the checkpoint."""

import os
from pathlib import Path


STOPPED_PREFIX = "[Studio] Arresto dopo il salvataggio: "


class StopAfterSave(Exception):
    pass


def attach_checkpoint_stop(runner):
    configured = os.getenv("MICRODUCK_STOP_FILE")
    if not configured:
        return runner
    marker = Path(configured)
    save, learn = runner.save, runner.learn

    def save_then_check(path, *args, **kwargs):
        result = save(path, *args, **kwargs)
        if marker.is_file():
            raise StopAfterSave(Path(path).name)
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
