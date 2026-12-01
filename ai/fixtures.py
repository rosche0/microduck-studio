"""Reproduce the external Italian speech and vision test fixtures."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import tarfile
from urllib.request import urlopen


FLEURS = ("https://huggingface.co/datasets/google/fleurs/resolve/"
          "70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/it_it/audio/dev.tar.gz?download=true")
FACE_DATA = ("https://raw.githubusercontent.com/ageitgey/face_recognition/"
             "9f3061aaeed9a8756d2c970f5dfe066617a8281d/examples/")
IMAGES = {
    "coco-cats.jpg": ("https://huggingface.co/datasets/huggingface/documentation-images/resolve/"
                      "447a7d2cbebe792590e88469dd79279323aa7721/coco_sample.png",
                      "cf6f3c4befa148732c7453e0de5afab00f682427435fead2d88b07a9615cdac2"),
    "street.jpg": ("https://raw.githubusercontent.com/ultralytics/ultralytics/"
                   "18602b058378656b6f7674eafb468b80366694e3/ultralytics/assets/bus.jpg",
                   "c02019c4979c191eb739ddd944445ef408dad5679acab6fd520ef9d434bfbc63"),
    "face-a1.jpg": (FACE_DATA + "obama.jpg", "0930e3aa8cae5920329c0c8cbc6a2ab70f47b0e67b432875beaa95cbf7e741f6"),
    "face-a2.jpg": (FACE_DATA + "obama2.jpg", "a7efcc907375274796f39646510704aa86672d59f6d5469d69af3c85590976a6"),
    "face-b.jpg": (FACE_DATA + "biden.jpg", "3c17508bb91554c637a2eabddfae790e5bb1caba93130814fc2ac50be9760c4c"),
}
COMMAND_FILE = "comando-vai-avanti.mp3"
COMMAND_URL = "https://tatoeba.org/en/audio/download/993488"
COMMAND_SHA256 = "5162bc4908f2baeedcacbde6d413338814f2a9640cd9ecb7c35ab253b8503d9c"
SPEECH = [
    ("10020283897811844164.wav", "110ff2cf03c37e167eae3058a657814576de10601edccbc6cc2cb34433373380",
     "Non appena usciti dalla corrente, tornare a nuoto non risulterà più difficile del normale."),
    ("10055650398672901952.wav", "7a27af3eb6b8bb7104aa80d3226eab472a110a89d31a8d2a3269a4ba4b8e9c6b",
     "Tutti sanno che l'Argentina vanta una delle migliori squadre e i migliori giocatori di polo al mondo."),
    ("10165734210172752151.wav", "41e1bfdf7e59ebbd1f837f4a31a12abd4d528f03f895db313adde272aa9f1282",
     "Nel giro di due ore sono esplose altre tre bombe nelle vicinanze degli edifici governativi."),
]


def matches(path: Path, expected: str) -> bool:
    return path.is_file() and sha256(path.read_bytes()).hexdigest() == expected


def write_fixture(path: Path, expected: str, data: bytes) -> None:
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Hash del campione imprevisto: {path.name}")
    path.write_bytes(data)


def prepare_fixtures(out: Path, cache: Path | None = None) -> None:
    out.mkdir(parents=True, exist_ok=True)
    assets = {**IMAGES, COMMAND_FILE: (COMMAND_URL, COMMAND_SHA256)}
    for name, (url, digest) in assets.items():
        file = out / name
        if matches(file, digest):
            continue
        if cache is not None and matches(cache / name, digest):
            data = (cache / name).read_bytes()
        else:
            with urlopen(url, timeout=60) as response:
                data = response.read()
        write_fixture(file, digest, data)
    samples = [{"file": "fleurs-it-dev-" + name, "path": "dev/" + name, "reference": text, "sha256": digest}
               for name, digest, text in SPEECH]
    missing = {}
    for sample in samples:
        file, digest = out / sample["file"], sample["sha256"]
        if matches(file, digest):
            continue
        if cache is not None and matches(cache / file.name, digest):
            write_fixture(file, digest, (cache / file.name).read_bytes())
        else:
            missing[sample["path"]] = (file, digest)
    if missing:
        with urlopen(FLEURS, timeout=60) as response, tarfile.open(fileobj=response, mode="r|gz") as archive:
            for entry in archive:
                if entry.isfile() and entry.name in missing:
                    file, digest = missing.pop(entry.name)
                    write_fixture(file, digest, archive.extractfile(entry).read())
                    if not missing:
                        break
    if missing:
        raise ValueError(f"File audio mancanti nell'archivio FLEURS: {list(missing)}")
    (out / "speech.json").write_text(json.dumps(samples, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(IMAGES)} immagini e {len(samples) + 1} registrazioni umane verificate.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("runs/assistant-fixtures"))
    parser.add_argument("--from-local", type=Path)
    args = parser.parse_args()
    prepare_fixtures(args.out, args.from_local)


if __name__ == "__main__":
    main()
