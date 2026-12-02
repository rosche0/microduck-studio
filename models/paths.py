"""Separate installed, read-only resources from the user's saved work."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSTALLED = (ROOT / "build-info.json").is_file()
if INSTALLED:
    default_profile = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "Microduck Studio"
else:
    default_profile = ROOT
PROFILE = Path(os.environ.get("MICRODUCK_PROFILE_DIR", default_profile)).expanduser().resolve()
RUNS = PROFILE / "runs"
ASSISTANT_DATA = PROFILE / "assistant" if PROFILE != ROOT else ROOT / ".runtime" / "assistant"
CAD = RUNS / "cad" if PROFILE != ROOT else ROOT / "mechanical" / "reference"
