"""Strict, time-limited application intents for the simulated controller."""

from dataclasses import dataclass
from math import isfinite
from typing import Protocol


class Controller(Protocol):
    torque: bool

    def command(self, twist=..., head=...) -> None: ...
    def command_mouth(self, opening: float) -> None: ...
    def state(self) -> dict: ...
    def trigger(self, name: str) -> None: ...


SLOTS = {
    "move": {"vx", "vy", "yaw_rate"},
    "look": {"yaw", "pitch"},
    "sit_stand": set(),
    "mouth": {"opening"},
    "stop": set(),
}


@dataclass(frozen=True)
class Intent:
    action: str
    arguments: dict[str, float]
    received_at: float
    expires_at: float


def parse_intent(payload: dict, observed_time: float) -> Intent:
    if not isinstance(payload, dict) or set(payload) != {"action", "arguments", "ttl_ms"}:
        raise ValueError("Il comando deve avere azione, argomenti e scadenza")
    action = payload["action"]
    arguments = payload["arguments"]
    ttl = payload["ttl_ms"]
    if not isinstance(action, str) or action not in SLOTS:
        raise ValueError("Azione non disponibile nel controller")
    if not isinstance(arguments, dict) or set(arguments) != SLOTS[action]:
        raise ValueError("Argomenti fuori contratto per l'azione richiesta")
    if type(ttl) is not int or ttl not in range(1, 501):
        raise ValueError("La scadenza deve essere compresa fra 1 e 500 ms")
    if not all(type(value) in (float, int) and -1e6 <= value <= 1e6 and isfinite(value)
               for value in arguments.values()):
        raise ValueError("Gli argomenti devono essere numeri finiti")
    if not isfinite(observed_time):
        raise ValueError("Tempo osservato non finito")
    return Intent(action, dict(arguments), float(observed_time), float(observed_time) + ttl / 1000)


class IntentGate:
    """Translate only high-level requests while supervising simulated posture."""

    def __init__(self, controller: Controller):
        self.controller = controller
        self.active: Intent | None = None

    def offer(self, payload: dict) -> None:
        self.active = parse_intent(payload, self.controller.state()["time_s"])

    def tick(self) -> str:
        status = self.controller.state()
        intent = self.active
        if intent is None or status["time_s"] < intent.received_at or status["time_s"] + 1e-10 >= intent.expires_at:
            return self.stop("expired")
        if intent.action == "stop":
            return self.stop("stopped")
        safe = self.controller.torque and status["upright"] >= 0.9 and status["xyz_m"][2] >= 0.092
        if intent.action == "sit_stand":
            seated = status["policy"] == "alpha_sitstand" and status["upright"] >= 0.9
            if not self.controller.torque or not (safe or seated):
                return self.stop("posture_blocked")
            self.stop("stopped")
            self.controller.trigger("alpha_sitstand")
            return "accepted"
        if not safe:
            return self.stop("posture_blocked")
        args = intent.arguments
        if intent.action == "mouth":
            if not 0 <= args["opening"] <= 1:
                return self.stop("invalid_opening")
            try:
                self.controller.command_mouth(args["opening"])
            except ValueError:
                return self.stop("mouth_unavailable")
            self.active = None
            return "accepted"
        if intent.action == "move":
            twist = (args["vx"], args["vy"], args["yaw_rate"])
            self.controller.command(twist=twist)
        else:
            self.controller.command(head=(0.0, args["pitch"], args["yaw"], 0.0))
        return "accepted"

    def stop(self, reason: str) -> str:
        self.active = None
        self.controller.command()
        return reason
