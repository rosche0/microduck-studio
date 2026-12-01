"""Italian dialogue and typed requests bounded by an independent controller."""

from dataclasses import dataclass
from pathlib import Path
import re
from time import monotonic

from ai.dialogue import Dialogue
from ai.intents import IntentGate
from ai.memory import DEFAULT_PERSONALITY, Memory
from ai.vision import Detection, Vision
from ai.voice import Voice


@dataclass(frozen=True)
class Request:
    action: str
    args: tuple[tuple[str, float], ...] = ()
    duration_s: float = 0.0

    def payload(self) -> dict:
        return {"action": self.action, "arguments": dict(self.args), "ttl_ms": 400}


STOP = Request("stop")
SIT = Request("sit_stand")
REQUESTS = {
    **dict.fromkeys(("stop", "fermo", "fermati", "arrestati", "no fermati"), STOP),
    **dict.fromkeys(("cammina", "avanza", "cammina avanti", "vai avanti", "cammina piano"),
                    Request("move", (("vx", 0.15), ("vy", 0), ("yaw_rate", 0)), 1.8)),
    "cammina veloce": Request("move", (("vx", 0.25), ("vy", 0), ("yaw_rate", 0)), 1.8),
    "guarda a sinistra": Request("look", (("yaw", 0.7), ("pitch", 0)), 1.4),
    "guarda a destra": Request("look", (("yaw", -0.7), ("pitch", 0)), 1.4),
    "siediti": SIT,
    "alzati": SIT,
    "apri il becco": Request("mouth", (("opening", 1.0),)),
    "chiudi il becco": Request("mouth", (("opening", 0.0),)),
}


def normalized(text: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", text.casefold()))


def request_for(text: str, *, seated: bool) -> Request | None:
    phrase = normalized(text)
    if phrase.startswith("per favore "):
        phrase = phrase.removeprefix("per favore ")
    if phrase in (("siediti",) if seated else ("alzati",)):
        return None
    return REQUESTS.get(phrase)


class AssistDrive:
    """Keep the original gate's 400 ms lease inside a finite user request."""

    def __init__(self, controller) -> None:
        self.gate = IntentGate(controller)
        self.request: Request | None = None
        self.sim_deadline = self.wall_deadline = 0.0

    def start(self, request: Request) -> str:
        if request.action == "stop":
            self.stop()
            return "stopped"
        self.gate.offer(request.payload())
        status = self.gate.tick()
        self.request = request if status == "accepted" and request.duration_s else None
        if self.request is not None:
            self.sim_deadline = self.gate.controller.state()["time_s"] + request.duration_s
            self.wall_deadline = monotonic() + request.duration_s + 0.75
        return status

    def tick(self) -> str:
        if self.request is None:
            return "idle"
        now = self.gate.controller.state()["time_s"]
        if now + 1e-8 >= self.sim_deadline or monotonic() >= self.wall_deadline:
            self.stop()
            return "expired"
        if now + 1e-8 >= self.gate.active.expires_at:
            self.gate.offer(self.request.payload())
        status = self.gate.tick()
        if status != "accepted":
            self.request = None
        return status

    def stop(self) -> None:
        self.request = None
        self.gate.stop("stopped")


@dataclass(frozen=True)
class Reply:
    text: str
    tokens: int = 0
    tokens_per_s: float = 0.0


def vision_summary(vision: list[Detection]) -> str:
    counts = {}
    for item in vision:
        counts[item.label] = counts.get(item.label, 0) + 1
    if not counts:
        return "Nell'immagine analizzata non ho rilevato oggetti sopra la soglia del modello."
    return "Nell'ultima immagine analizzata ho rilevato " + ", ".join(
        f"{count} × {label}" for label, count in counts.items()
    ) + "."


class Assistant:
    def __init__(self, data_dir: Path, *, gpu: bool = True) -> None:
        self.memory = Memory(data_dir / "assistant.sqlite3")
        self.dialogue = Dialogue(data_dir / "llama.log", gpu=gpu)
        self.voice = Voice()
        self.vision = Vision()

    def respond(self, text: str, context: str) -> Reply:
        text = text.strip()
        if not text or len(text) > 700:
            raise ValueError("Inserisci da 1 a 700 caratteri.")
        personality = self.memory.preference("personality", DEFAULT_PERSONALITY)
        note = self.memory.preference("note")
        system = (
            "Sei Microduck, assistente del gemello digitale. Rispondi in italiano in massimo tre frasi. "
            "Per le misure e la scena usa solo il contesto dato. "
            "Dichiara i dati mancanti quando una misura non è fornita. "
            "Non affermare di aver mosso il robot. "
            f"Stile di risposta: {personality[:220]}\n"
            f"Nota dell'utente: {note[:300]}\nContesto: {context[:900]}"
        )
        # The context of the small GGUF is bounded. Keep the four latest turns.
        recent = self.memory.recent(8)
        for message in recent:
            message["content"] = message["content"][:220]
        completion = self.dialogue.complete(
            [{"role": "system", "content": system}, *recent, {"role": "user", "content": text}],
        )
        self.memory.append(text, completion.text)
        return Reply(completion.text, completion.tokens, completion.tokens_per_s)

    def close(self) -> None:
        self.dialogue.close()
