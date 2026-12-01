"""Install and verify the checksummed local assistant engines and models."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
import json
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen
from zipfile import ZipFile

from models.sources import ROOT, SOURCES


ASSETS = SOURCES / "assistant"
RUNTIME = ASSETS / "runtime"
LOCK = ROOT / "models" / "assistant.lock.json"
SERVER = RUNTIME / "llama-server.exe"


def catalog() -> list[dict]:
    return json.loads(LOCK.read_text(encoding="utf-8"))["artifacts"]


def valid(file: Path, entry: dict) -> bool:
    if not file.is_file() or file.stat().st_size != entry["bytes"]:
        return False
    with file.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest() == entry["sha256"]


def ready() -> bool:
    return SERVER.is_file() and all(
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


def runtime_files(entry: dict, install: bool) -> int:
    count = 0
    with ZipFile(ASSETS / entry["path"]) as archive:
        for item in archive.infolist():
            filename = Path(item.filename).name
            if item.is_dir() or (filename != SERVER.name and not filename.lower().endswith(".dll")):
                continue
            file = RUNTIME / filename
            with archive.open(item) as source:
                digest = file_digest(source, "sha256").hexdigest()
            if not valid(file, {"bytes": item.file_size, "sha256": digest}):
                if not install:
                    raise ValueError(f"Runtime locale mancante o modificato: {filename}")
                with archive.open(item) as source, NamedTemporaryFile(dir=RUNTIME, delete=False) as target:
                    shutil.copyfileobj(source, target, length=4 << 20)
                try:
                    Path(target.name).replace(file)
                finally:
                    Path(target.name).unlink(missing_ok=True)
            count += 1
    return count


def prepare(*, verify: bool = False, cache: Path | None = None) -> None:
    entries = catalog()
    if verify:
        for entry in entries:
            if not valid(ASSETS / entry["path"], entry):
                raise ValueError(f"Artefatto assistente mancante o modificato: {entry['path']}")
    else:
        with ThreadPoolExecutor(max_workers=5) as executor:
            list(executor.map(lambda entry: obtain(entry, cache), entries))
        RUNTIME.mkdir(parents=True, exist_ok=True)
    files = sum(runtime_files(entry, install=not verify) for entry in entries if entry.get("archive"))
    if not SERVER.is_file() or files < 2:
        raise ValueError("Bundle llama.cpp incompleto")
    print(f"{len(entries)} artefatti AI e {files} file del runtime verificati")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--from-local", type=Path)
    args = parser.parse_args()
    prepare(verify=args.verify, cache=args.from_local)


if __name__ == "__main__":
    main()
