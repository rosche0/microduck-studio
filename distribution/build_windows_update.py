"""Build a Windows update for a compatible installation of Microduck Studio."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from desktop.version import VERSION
from distribution.build_windows import INCLUDED, checksum, git, runtime_manifest
from models.sources import ROOT


LOCKS = ("requirements-win.lock.txt", "requirements-ai-win.lock.txt",
         "models/sources.lock.json", "models/assistant.lock.json")


def build(compiler: Path, installed: Path, output: Path) -> Path:
    if git("status", "--porcelain"):
        raise ValueError("Usa un checkout pulito per costruire l’aggiornamento.")
    previous = json.loads((installed / "build-info.json").read_text(encoding="utf-8"))
    base, old_version = previous["revision"], previous["version"]
    revision = git("rev-parse", "HEAD")
    if not (re.fullmatch(r"[a-f0-9]{40}", base) and re.fullmatch(r"\d+\.\d+\.\d+", old_version)):
        raise ValueError("La copia installata ha dati di versione non validi.")
    if tuple(map(int, old_version.split("."))) >= tuple(map(int, VERSION.split("."))):
        raise ValueError("La versione di destinazione deve essere più recente.")
    subprocess.run(["git", "merge-base", "--is-ancestor", base, revision], cwd=ROOT, check=True)
    if git("diff", "--name-only", base, revision, "--", *LOCKS):
        raise ValueError("Le dipendenze o gli asset sono cambiati. Costruisci il setup completo.")
    if git("diff", "--no-renames", "--diff-filter=D", "--name-only", base, revision, "--", *INCLUDED):
        raise ValueError("Sono stati rimossi file del programma. Costruisci il setup completo.")
    files = git("diff", "--no-renames", "--name-only", base, revision, "--", *INCLUDED).splitlines()
    if not files:
        raise ValueError("La revisione non contiene file da aggiornare.")
    interpreter = installed / ".runtime" / "python" / "python.exe"
    runtime = runtime_manifest(interpreter)
    subprocess.run([str(interpreter), "-B", "-m", "models.sources", "--verify"], cwd=installed, check=True)
    metadata = {**previous, "version": VERSION, "revision": revision, "runtime": runtime,
                "update_base": base, "update_base_version": old_version}
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="duck-update-") as work:
        staging = Path(work)
        archive, payload = staging / "checkout.zip", staging / "payload"
        subprocess.run(["git", "archive", "--format=zip", "-o", str(archive), revision, "--",
                        *files, "desktop/studio.ico"], cwd=ROOT, check=True)
        with ZipFile(archive) as source:
            source.extractall(payload)
        (payload / "build-info.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        shipped = {path.relative_to(payload).as_posix(): checksum(path)
                   for path in sorted(payload.rglob("*")) if path.is_file()}
        command = [str(compiler), "/Qp", f"/DVersion={VERSION}", f"/DUpdateFromVersion={old_version}",
                   f"/DUpdateFromRevision={base}", f"/DUpdateToRevision={revision}", f"/DStage={payload}",
                   f"/DOutput={output}", str(ROOT / "distribution" / "studio.iss")]
        subprocess.run(command, cwd=ROOT, check=True)
    setup = output / f"Microduck-Studio-{VERSION}-Aggiornamento.exe"
    result = {**metadata, "installer": setup.name, "installer_bytes": setup.stat().st_size,
              "installer_sha256": checksum(setup), "payload_sha256": shipped}
    (output / "build-info.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return setup


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--iscc", type=Path, required=True)
    cli.add_argument("--installed", type=Path,
                     default=Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Microduck Studio")
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    print(build(args.iscc.resolve(), args.installed.resolve(), args.out.resolve()))


if __name__ == "__main__":
    main()
