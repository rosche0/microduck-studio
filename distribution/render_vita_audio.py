"""Render Studio's sound bank with the pinned Pollen Microduck Rust source."""

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import wave
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


UPSTREAM = "1f24c194a72783e678b92df03f457db601e51544"
SOURCES = {
    "personality.rs": "17f738ab3940ff084a808c61aa5e76e6e7e4f4e0c1fea9323fd0daa090a6c0cd",
    "rng.rs": "d697f7b2e318add8547c22360f94bf8be638e0513f69b6847e7cb20c307122be",
    "synth.rs": "2cff1e97cac3ae16d6d384ecd25b709a81937654942df2fee5c572b89818b4c6",
    "voices.rs": "5f7fb043d39ffa3ebbac27155789348ff68c869ccf0c7d415bb13b44bbaa88b2",
}

# This small driver only chooses seeds and writes samples. The four upstream modules
# supply the same synthesis functions as the robot's voice bank.
DRIVER = r"""
mod personality;
mod rng;
mod synth;
mod voices;

use personality::Personality;
use std::{env, fs, io, path::Path};

type Recipe = fn(&Personality, u32) -> Vec<f32>;

fn main() -> io::Result<()> {
    let output_arg = env::args_os().nth(1).expect("output directory");
    let output = Path::new(&output_arg);
    let recipes: [(&str, Recipe); 6] = [
        ("alarm", voices::alarm), ("bwep", voices::bwep), ("chirp", voices::chirp),
        ("coo", voices::coo), ("greet", voices::greet), ("inquire", voices::inquire),
    ];
    for (name, seed) in [("curious", 194), ("playful", 4050), ("shy", 6200)] {
        let personality = Personality::from_seed(seed);
        fs::create_dir(output.join(name))?;
        for (family, sample) in recipes {
            for variant in 0..4 {
                let mut pcm = Vec::new();
                for value in sample(&personality, variant) {
                    if !value.is_finite() {
                        return Err(io::Error::other("non-finite sample"));
                    }
                    let scaled = (value.clamp(-1., 1.) * 32767.).round() as i16;
                    pcm.extend_from_slice(&scaled.to_le_bytes());
                }
                fs::write(output.join(name).join(format!("{family}-{variant}.pcm")), pcm)?;
            }
        }
    }
    Ok(())
}
"""


def build(compiler: Path, source: Path, output: Path) -> None:
    with TemporaryDirectory(prefix="microduck-vita-audio-") as directory:
        work = Path(directory)
        for name, digest in SOURCES.items():
            path = source / name
            if sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError(f"{name} non corrisponde alla revisione Pollen {UPSTREAM}.")
            shutil.copyfile(path, work / name)
        (work / "render.rs").write_text(DRIVER, encoding="utf-8")
        binary = work / "render-vita.exe"
        subprocess.run([str(compiler), "--edition=2024", "-O", "-A", "dead_code", str(work / "render.rs"),
                        "-o", str(binary)], check=True)
        samples = work / "samples"
        samples.mkdir()
        subprocess.run([str(binary), str(samples)], check=True)
        output.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(output, "w") as bank:
            for pcm in sorted(samples.glob("*/*.pcm")):
                sound = BytesIO()
                with wave.open(sound, "wb") as stream:
                    stream.setparams((1, 2, 48_000, 0, "NONE", "not compressed"))
                    stream.writeframes(pcm.read_bytes())
                member = pcm.relative_to(samples).with_suffix(".wav").as_posix()
                bank.writestr(ZipInfo(member), sound.getvalue(), compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--rustc", type=Path, required=True)
    cli.add_argument("--source", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    build(args.rustc.resolve(), args.source, args.out)
