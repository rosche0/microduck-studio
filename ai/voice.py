"""Local Italian speech recognition, synthesis and PortAudio I/O."""

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from threading import Event
import wave

import numpy as np

from models.assistant_assets import ASSETS


VOICE = "it_IT-paola-medium.onnx"
MAX_INPUT_BYTES = 32 * 1024 * 1024
MAX_INPUT_SECONDS = 45


@dataclass(frozen=True)
class Transcript:
    text: str
    duration_s: float


class Voice:
    def __init__(self) -> None:
        self.recognizer = None
        self.synthesizer = None

    def transcribe(self, audio: Path | bytes) -> Transcript:
        from faster_whisper import WhisperModel

        payload = audio.stat().st_size if isinstance(audio, Path) else len(audio)
        if not 0 < payload <= MAX_INPUT_BYTES:
            raise ValueError("Il file audio deve contenere al massimo 32 MB.")
        pcm = decode_pcm(audio)
        seconds = len(pcm) / 16000
        if not 0 < seconds <= MAX_INPUT_SECONDS:
            raise ValueError("Scegli una registrazione di durata fino a 45 secondi.")
        if self.recognizer is None:
            self.recognizer = WhisperModel(str(ASSETS / "whisper-small"), device="cpu", compute_type="int8",
                                           cpu_threads=4, local_files_only=True)
        segments, _info = self.recognizer.transcribe(
            pcm, language="it", beam_size=3, condition_on_previous_text=False, temperature=0.0,
            vad_filter=True, vad_parameters={"min_speech_duration_ms": 150, "speech_pad_ms": 240},
        )
        return Transcript(" ".join(segment.text.strip() for segment in segments).strip(), seconds)

    def synthesize(self, text: str) -> bytes:
        from piper import PiperVoice

        if not text.strip() or len(text) > 1600:
            raise ValueError("La sintesi accetta da 1 a 1600 caratteri.")
        if self.synthesizer is None:
            self.synthesizer = PiperVoice.load(ASSETS / "piper" / VOICE)
        data = BytesIO()
        with wave.open(data, "wb") as stream:
            self.synthesizer.synthesize_wav(text, stream)
        return data.getvalue()


def decode_pcm(audio: Path | bytes) -> np.ndarray:
    import av

    resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
    samples = []
    count = 0
    with av.open(str(audio) if isinstance(audio, Path) else BytesIO(audio), mode="r") as source:
        if not source.streams.audio:
            raise ValueError("Il file non contiene una traccia audio.")
        for frame in source.decode(audio=0):
            for output in resampler.resample(frame):
                samples.append(output.to_ndarray().ravel())
                count += output.samples
            if count > MAX_INPUT_SECONDS * 16000:
                raise ValueError("Scegli una registrazione di durata fino a 45 secondi.")
    samples.extend(frame.to_ndarray().ravel() for frame in resampler.resample(None))
    if not samples:
        raise ValueError("La traccia audio non contiene campioni.")
    return np.concatenate(samples).astype(np.float32) / 32768


def record(stop: Event, max_seconds: float = 12.0, device=None) -> bytes:
    import sounddevice as sd

    rate = int(sd.query_devices(device, "input")["default_samplerate"])
    frames = []
    frames_left = round(max_seconds * rate)
    with sd.RawInputStream(samplerate=rate, channels=1, dtype="int16", device=device) as stream:
        while frames_left > 0 and not stop.is_set():
            chunk, overflow = stream.read(min(frames_left, 1024))
            if overflow:
                raise RuntimeError("Il flusso del microfono ha perso campioni. Riprova.")
            frames.append(bytes(chunk))
            frames_left -= len(chunk) // 2
    if not frames:
        raise ValueError("Nessun campione acquisito dal microfono.")
    buffer = BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        out.writeframes(b"".join(frames))
    return buffer.getvalue()


def wav_duration(audio: bytes) -> float:
    with wave.open(BytesIO(audio)) as stream:
        return stream.getnframes() / stream.getframerate()


def play(audio: bytes, cancel: Event | None = None) -> int:
    import sounddevice as sd

    with wave.open(BytesIO(audio)) as wav:
        with sd.RawOutputStream(samplerate=wav.getframerate(), channels=wav.getnchannels(),
                                dtype="int16") as stream:
            while wav.tell() < wav.getnframes() and (cancel is None or not cancel.is_set()):
                if stream.write(wav.readframes(1024)):
                    raise RuntimeError("Il dispositivo audio ha perso campioni durante la riproduzione.")
        return wav.tell()
