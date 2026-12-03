"""Build the offline Windows installer from a clean Git revision and pinned local assets."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from desktop.version import VERSION
from models.assistant_assets import catalog
from models.sources import LOCK, ROOT


INCLUDED = (
    "desktop", "ai", "simulation", "models", "training", "firmware", "mechanical",
    "electronics", "manufacturing", "documentation", "README.md", "CHANGELOG.md",
    "Apri-Microduck.cmd",
)


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True, encoding="utf-8").strip()


def checksum(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def copy_checked(source: Path, destination: Path, expected: str) -> None:
    if not source.is_file() or checksum(source) != expected:
        raise ValueError(f"Sorgente mancante o modificata: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)


def runtime_manifest(interpreter: Path) -> dict:
    probe = (
        "import importlib.metadata as m,json,platform,sys;"
        "b=m.distribution('better-actuator-models');"
        "print(json.dumps({'version':list(sys.version_info[:3]),'architecture':platform.machine(),"
        "'prefix':sys.prefix,'packages':{d.metadata['Name'].lower():d.version for d in m.distributions()},"
        "'bam':json.loads(b.read_text('direct_url.json'))['vcs_info']['commit_id']}))"
    )
    info = json.loads(subprocess.check_output([str(interpreter), "-I", "-B", "-c", probe],
                                               text=True, encoding="utf-8"))
    if (info["version"] != [3, 12, 16] or info["architecture"].lower() != "amd64"
            or Path(info["prefix"]).resolve() != interpreter.parent.resolve()):
        raise ValueError("Il runtime del pacchetto deve essere CPython portabile 3.12.16 per Windows x64.")
    if info["bam"] != "62bd8ce12154340be97e06f7f41a0ca8f116d967":
        raise ValueError("Il runtime usa una revisione BAM diversa da quella fissata.")
    packages = {re.sub(r"[-_.]+", "-", name).lower(): version for name, version in info["packages"].items()}
    for lock in ("requirements-win.lock.txt", "requirements-ai-win.lock.txt"):
        locked = re.findall(r"^([\w-]+)==(\S+)$", (ROOT / lock).read_text(encoding="utf-8"), re.MULTILINE)
        for name, expected in locked:
            if packages.get(name.lower()) != expected:
                raise ValueError(f"{name} deve avere versione {expected} nel runtime portabile.")
    del info["prefix"]
    return info


def build(args) -> None:
    if git("status", "--porcelain"):
        raise ValueError("Usa un checkout pulito per costruire il setup.")
    for path in (args.iscc, args.runtime / "python.exe", args.runtime / "pythonw.exe",
                 args.crt / "msvcp140.dll", args.crt / "vcruntime140.dll"):
        if not path.is_file():
            raise FileNotFoundError(path)
    revision = git("rev-parse", "HEAD")
    args.out.mkdir(parents=True, exist_ok=True)
    # Inno Setup and the bundled meshes can hit the Win32 path limit under a deep checkout.
    with TemporaryDirectory(prefix="microduck-") as temp:
        staging = Path(temp)
        archive = staging / "checkout.zip"
        payload = staging / "payload"
        subprocess.run(["git", "archive", "--format=zip", "-o", str(archive), revision, *INCLUDED],
                       cwd=ROOT, check=True)
        with ZipFile(archive) as source:
            source.extractall(payload)
        for group, record in LOCK.items():
            for name, digest in record.get("files", {}).items():
                copy_checked(args.sources / group / name, payload / ".sources" / group / name, digest)
        for entry in catalog():
            relative = Path("assistant") / entry["path"]
            copy_checked(args.sources / relative, payload / ".sources" / relative, entry["sha256"])
        interpreter = payload / ".runtime" / "python"
        shutil.copytree(args.runtime, interpreter, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pdb"))
        for library in sorted(args.crt.glob("*.dll")):
            shutil.copyfile(library, interpreter / library.name)
        # Compose the checked upstream MJCF before installing so runtime assets can stay read-only.
        executable = interpreter / "python.exe"
        subprocess.run(
            [str(executable), "-B", "-E", "-s", "-c",
             "from simulation.twin import scene_path; scene_path('becco'); scene_path('appartamento'); scene_path('palla')"],
            cwd=payload, check=True,
        )
        metadata = {"version": VERSION, "revision": revision, "windows": "11 x64", "offline_assistant": True,
                    "runtime": runtime_manifest(executable)}
        (payload / "build-info.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        command = [str(args.iscc), "/Qp", f"/DVersion={VERSION}", f"/DStage={payload}",
                   f"/DOutput={args.out}", str(ROOT / "distribution" / "studio.iss")]
        subprocess.run(command, cwd=ROOT, check=True)
    setup = args.out / f"Microduck-Studio-{VERSION}-Windows-x64-Setup.exe"
    metadata.update({"installer": setup.name, "installer_bytes": setup.stat().st_size,
                     "installer_sha256": checksum(setup)})
    (args.out / "build-info.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    setup.with_suffix(".exe.sha256").write_text(f"{metadata['installer_sha256']}  {setup.name}\n", encoding="ascii")
    print(setup, f"{metadata['installer_bytes']} byte", metadata["installer_sha256"], sep="\n", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("iscc", "runtime", "sources", "crt", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    for name, value in vars(args).items():
        setattr(args, name, value.resolve())
    build(args)


if __name__ == "__main__":
    main()
