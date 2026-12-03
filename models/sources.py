"""Fetch and verify only the upstream files listed in the project lock."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from urllib.request import urlopen
import zipfile


ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / ".sources"
LOCK = json.loads((Path(__file__).with_name("sources.lock.json")).read_text(encoding="utf-8"))
RL = SOURCES / "microduck_rl"
POLICIES = SOURCES / "microduck-policies"
SCENES = RL / "src/mjlab_microduck/robot/microduck"


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def fetch(url: str) -> bytes:
    with urlopen(url, timeout=90) as response:
        return response.read()


def store_checked(destination: Path, content: bytes, checksum: str) -> None:
    if digest(content) != checksum:
        raise ValueError(f"SHA-256 diverso dalla revisione attesa: {destination.name}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as pending:
        temporary = Path(pending.name)
    try:
        temporary.write_bytes(content)
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def valid_file(path: Path, checksum: str) -> bool:
    return path.is_file() and digest(path.read_bytes()) == checksum


def verify() -> None:
    invalid = [
        f"{group}/{name}"
        for group, source in LOCK.items()
        for name, checksum in source.get("files", {}).items()
        if not valid_file(SOURCES / group / name, checksum)
    ]
    if invalid:
        raise ValueError(
            f"{len(invalid)} file sorgente mancanti o modificati, a partire da {invalid[0]}. "
            "Eseguire python -m models.sources per recuperarli."
        )


def prepare(local: Path | None = None) -> None:
    for group, source in LOCK.items():
        target = SOURCES / group
        missing = {
            name: checksum for name, checksum in source.get("files", {}).items()
            if not valid_file(target / name, checksum)
        }
        if not missing:
            continue
        if "archive" in source:
            if local and (local / group / ".git").exists():
                for name, checksum in missing.items():
                    # Raw Git blobs are unaffected by the host's CRLF settings.
                    content = subprocess.check_output(
                        ["git", "-C", str(local / group), "show", f"{source['revision']}:{name}"]
                    )
                    store_checked(target / name, content, checksum)
            else:
                raw_archive = fetch(source["archive"])
                if "archive_sha256" in source and digest(raw_archive) != source["archive_sha256"]:
                    raise ValueError(f"SHA-256 diverso dall’archivio atteso: {group}")
                prefix = source.get("archive_prefix", f"{group}-{source['revision']}/")
                with zipfile.ZipFile(io.BytesIO(raw_archive)) as archive:
                    for name, checksum in missing.items():
                        # Individual members are checked before writing.
                        store_checked(target / name, archive.read(prefix + name), checksum)
        else:
            for name, checksum in missing.items():
                cached = local / group / name if local else None
                content = cached.read_bytes() if cached and cached.is_file() else fetch(source["download"] + name)
                store_checked(target / name, content, checksum)
        print(f"{group} @ {source['revision']} — {len(missing)} file verificati")
    verify()


def main() -> None:
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("--from-local", type=Path, help="Cartella con cloni già disponibili")
    command.add_argument("--verify", action="store_true", help="Controlla i file locali senza scaricarli")
    args = command.parse_args()
    if args.verify:
        verify()
        print("SHA-256 upstream verificati")
    else:
        prepare(args.from_local)


if __name__ == "__main__":
    main()
