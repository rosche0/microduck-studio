"""Start a project-owned llama.cpp process on an authenticated loopback endpoint."""

from dataclasses import dataclass
from http.client import HTTPException
import json
from pathlib import Path
from secrets import token_urlsafe
import socket
import subprocess
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import build_opener, ProxyHandler, Request

from models.assistant_assets import ASSETS, SERVER


MODEL_PATH = ASSETS / "chat" / "Qwen3-4B-Q4_K_M.gguf"
MODEL_ALIAS = "Microduck-Qwen3-4B"


@dataclass(frozen=True)
class Completion:
    text: str
    tokens: int
    tokens_per_s: float


class Dialogue:
    def __init__(self, log: Path, *, gpu: bool = True) -> None:
        self.log = log
        self.gpu = gpu
        self.process: subprocess.Popen | None = None
        self.endpoint = ""
        self.key = ""
        self.backend = ""
        self.opener = build_opener(ProxyHandler({}))

    def _json(self, route: str, payload=None, *, timeout: float = 65) -> dict:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = Request(self.endpoint + route, data=data, headers={
            "Authorization": "Bearer " + self.key, "Content-Type": "application/json",
        })
        with self.opener.open(request, timeout=timeout) as response:
            return json.load(response)

    def _start(self, gpu: bool) -> None:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        self.endpoint = f"http://127.0.0.1:{port}"
        self.key = token_urlsafe(27)
        flags = ["--device", "CUDA0", "-ngl", "99"] if gpu else ["--device", "none", "-ngl", "0"]
        argv = [
            str(SERVER), "-m", str(MODEL_PATH), "--alias", MODEL_ALIAS, "--host", "127.0.0.1",
            "--port", str(port), "--api-key", self.key, "--no-webui", "-c", "3072", "-np", "1",
            "-t", "4", "--no-context-shift",
            *flags,
        ]
        self.log.parent.mkdir(parents=True, exist_ok=True)
        with self.log.open("ab") as log:
            self.process = subprocess.Popen(
                argv, cwd=SERVER.parent, stdout=log, stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        deadline = monotonic() + 85
        while self.process.poll() is None and monotonic() < deadline:
            try:
                models = self._json("/v1/models", timeout=1)
                if any(model["id"] == MODEL_ALIAS for model in models["data"]):
                    self.backend = "CUDA" if gpu else "CPU"
                    return
            except (OSError, ValueError, HTTPException, KeyError):
                sleep(0.18)
        raise RuntimeError(f"llama.cpp non ha avviato il modello. Log in {self.log}")

    def start(self) -> None:
        if self.process is not None and self.process.poll() is None:
            return
        if not SERVER.is_file() or not MODEL_PATH.is_file():
            raise RuntimeError("Installa i modelli locali dalla pagina Assistente.")
        for use_gpu in ((True, False) if self.gpu else (False,)):
            try:
                self._start(use_gpu)
                return
            except (RuntimeError, OSError):
                self.close()
                if not use_gpu:
                    raise

    def complete(self, messages: list[dict]) -> Completion:
        self.start()
        try:
            result = self._json("/v1/chat/completions", {
                "model": MODEL_ALIAS, "messages": messages, "max_tokens": 220, "temperature": 0.25,
                "chat_template_kwargs": {"enable_thinking": False},
            })
        except (URLError, OSError, HTTPException):
            raise RuntimeError("Il motore conversazionale locale ha interrotto l'inferenza.") from None
        choice = result["choices"][0]["message"]
        text = choice["content"].strip()
        if not text:
            raise RuntimeError("Il motore conversazionale ha restituito un testo vuoto.")
        return Completion(text, int(result["usage"]["completion_tokens"]),
                          float(result.get("timings", {}).get("predicted_per_second", 0)))

    def close(self) -> None:
        process, self.process = self.process, None
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        self.backend = ""
