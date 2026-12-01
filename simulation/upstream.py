"""Reuse Pollen's CPU actuator setup and sensor implementations."""

from functools import lru_cache
import importlib.util
import sys

from models.sources import RL


@lru_cache(maxsize=1)
def runtime():
    # This package's root __init__ is empty. The simulation subpackage has
    # no dependency on importing the CUDA training task registry.
    upstream_src = str(RL / "src")
    if upstream_src not in sys.path:
        sys.path.insert(0, upstream_src)
    from mjlab_microduck.sim import body_server, camera, tof
    return body_server, camera, tof


@lru_cache(maxsize=1)
def inference():
    source = RL / "scripts/infer_policy.py"
    if not source.is_file():
        raise FileNotFoundError("Asset upstream assenti. Eseguire python -m models.sources.")
    spec = importlib.util.spec_from_file_location("_pollen_infer_policy", source)
    module = importlib.util.module_from_spec(spec)
    if sys.platform == "win32":
        # Only the Linux terminal loop needs these two modules. The GUI
        # supplies its own input. Leave the checked source on disk untouched.
        original = source.read_text(encoding="utf-8")
        for line in ("import termios\n", "import tty\n"):
            if original.count(line) != 1:
                raise ValueError("Il sorgente upstream è cambiato. Riesaminare il port Windows.")
            original = original.replace(line, "")
        exec(compile(original, str(source), "exec"), module.__dict__)
    else:
        spec.loader.exec_module(module)
    return module
