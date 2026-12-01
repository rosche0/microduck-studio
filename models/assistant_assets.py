"""Install and verify the checksummed local recognition models."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
import json
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen

from models.sources import ROOT, SOURCES


ASSETS = SOURCES / "assistant"
LOCK = ROOT / "models" / "assistant.lock.json"


def catalog() -> list[dict]:
    return json.loads(LOCK.read_text(encoding="utf-8"))["artifacts"]


def valid(file: Path, entry: dict) -> bool:
    if not file.is_file() or file.stat().st_size != entry["bytes"]:
        return False
    with file.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest() == entry["sha256"]


def ready() -> bool:
    return all(
        (ASSETS / entry["path"]).is_file() and (ASSETS / entry["path"]).stat().st_size == entry["bytes"]
        for entry in catalog()
    )


def obtain(entry: dict, cache: Path | None) -> None:
    destination = ASSETS / entry["path"]
    if valid(destination, entry):
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    original = cache / entry["path"] if cache else None
    print(f"Acquisizione {entry['path']} ({entry['bytes'] / 1e6:.1f} MB)", flush=True)
    with NamedTemporaryFile(dir=destination.parent, delete=False) as pending:
        temporary = Path(pending.name)
    try:
        with temporary.open("wb") as stream:
            if original is not None and original.is_file():
                with original.open("rb") as source:
                    shutil.copyfileobj(source, stream, length=4 << 20)
            else:
                request = Request(entry["url"], headers={"User-Agent": "Microduck-Studio"})
                with urlopen(request, timeout=90) as source:
                    shutil.copyfileobj(source, stream, length=4 << 20)
        if not valid(temporary, entry):
            raise ValueError(f"Hash SHA-256 o dimensione non valida per {entry['path']}")
        temporary.replace(destination)
        print(f"Verificato {entry['path']}", flush=True)
    finally:
        temporary.unlink(missing_ok=True)


def prepare(*, verify: bool = False, cache: Path | None = None) -> None:
    entries = catalog()
    if verify:
        for entry in entries:
            if not valid(ASSETS / entry["path"], entry):
                raise ValueError(f"Artefatto assistente mancante o modificato: {entry['path']}")
    else:
        with ThreadPoolExecutor(max_workers=5) as executor:
            list(executor.map(lambda entry: obtain(entry, cache), entries))
    print(f"{len(entries)} artefatti di riconoscimento verificati.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--from-local", type=Path)
    args = parser.parse_args()
    prepare(verify=args.verify, cache=args.from_local)


if __name__ == "__main__":
    main()
