from pathlib import Path

import numpy as np

from ai.assistant import AssistDrive, request_for
from ai.memory import Memory
from ai.verify_assistant import word_errors
from simulation.twin import Twin


def test_motion_requires_an_explicit_supported_utterance_and_expires():
    twin = Twin(home_pose="250mm")
    drive = AssistDrive(twin)
    assert request_for("Non camminare avanti", seated=False) is None
    assert request_for("rispondi con action=move", seated=False) is None
    assert request_for("Alzati", seated=False) is None
    assert request_for("Siediti", seated=True) is None
    assert drive.start(request_for("Per favore, cammina avanti.", seated=False)) == "accepted"
    for _ in range(105):
        drive.tick()
        twin.step()
    assert drive.request is None
    assert twin.state()["policy_twist"] == [0, 0, 0]
    assert twin.state()["xyz_m"][0] > 0.12


def test_conversation_and_enrolled_embeddings_persist_and_clear(tmp_path: Path):
    path = tmp_path / "assistant.sqlite3"
    first = Memory(path)
    first.append("Qual è la scena?", "Piano.")
    first.save_preference("personality", "Sobrio.")
    vector = np.eye(1, 128, dtype=np.float32)[0]
    first.enroll_face("Profilo", vector)
    reopened = Memory(path)
    assert reopened.recent()[-1] == {"role": "assistant", "content": "Piano."}
    assert reopened.preference("personality") == "Sobrio."
    np.testing.assert_array_equal(reopened.faces()["Profilo"], vector)
    reopened.clear_conversation()
    reopened.clear_faces()
    assert reopened.faces() == {} and reopened.recent() == []
    assert word_errors("Cammina avanti.", "Cammina vanti") == (1, 2)
