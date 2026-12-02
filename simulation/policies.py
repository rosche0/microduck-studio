"""ONNX interface for the pinned Pollen Robotics policy bundle."""

import json
from pathlib import Path

import numpy as np
import onnxruntime as ort

from models.sources import POLICIES


OBSERVATIONS = 61
ACTIONS = 14
CONTROL_HZ = 50
LOCAL_WALK = "velstand_locale"


class PolicyBank:
    def __init__(self) -> None:
        manifest = json.loads((POLICIES / "manifest.json").read_text(encoding="utf-8"))
        declared = (manifest["schema_version"], manifest["model_api"], manifest["obs_len"],
                    manifest["action_len"], manifest["robot"]["control_hz"])
        if declared != (2, 1, OBSERVATIONS, ACTIONS, CONTROL_HZ):
            raise ValueError(f"Contratto policy inatteso: {declared}")
        self.metadata = {entry["file"].removesuffix(".onnx"): entry for entry in manifest["policies"]}
        self.reference_walk = next(name for name, entry in self.metadata.items() if entry.get("slot") == "walk")
        self.walk = self.reference_walk
        self.sessions: dict[str, ort.InferenceSession] = {}

    def session(self, name: str) -> ort.InferenceSession:
        if name in self.sessions:
            return self.sessions[name]
        session = self.read_session(POLICIES / self.metadata[name]["file"])
        self.sessions[name] = session
        return session

    @staticmethod
    def read_session(path: Path) -> ort.InferenceSession:
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        options.inter_op_num_threads = 1
        try:
            session = ort.InferenceSession(str(path), sess_options=options, providers=["CPUExecutionProvider"])
        except Exception as exc:
            raise ValueError(f"Impossibile caricare ONNX {path.name}. {exc}") from exc
        inputs, outputs = session.get_inputs(), session.get_outputs()
        if (len(inputs) != 1 or len(outputs) != 1 or
                inputs[0].shape != [1, OBSERVATIONS] or outputs[0].shape != [1, ACTIONS] or
                inputs[0].type != "tensor(float)" or outputs[0].type != "tensor(float)"):
            raise ValueError(f"Firma ONNX incompatibile: {path.name}. Richieste matrici float [1,61] e [1,14].")
        return session

    @classmethod
    def with_walk_candidate(cls, path: Path) -> "PolicyBank":
        if path.suffix.casefold() != ".onnx" or not path.is_file():
            raise ValueError("Seleziona un file ONNX di VelStand esportato in locale.")
        session = cls.read_session(path)
        task = session.get_modelmeta().custom_metadata_map.get("task_id", "")
        if task and not task.startswith("Mjlab-VelStand-"):
            raise ValueError(f"Il task {task} usa un altro comportamento. Per questa prova scegli VelStand.")
        bank = cls()
        bank.metadata[LOCAL_WALK] = dict(bank.metadata[bank.walk])
        bank.sessions[LOCAL_WALK] = session
        bank.walk = LOCAL_WALK
        return bank

    def action(self, name: str, observation: np.ndarray) -> np.ndarray:
        session = self.session(name)
        if observation.shape != (OBSERVATIONS,) or not np.isfinite(observation).all():
            raise ValueError("Osservazione ONNX fuori contratto")
        result = session.run(None, {session.get_inputs()[0].name: observation[None, :]})[0][0]
        if not np.isfinite(result).all():
            raise FloatingPointError(f"Output ONNX non finito: {name}")
        return result
