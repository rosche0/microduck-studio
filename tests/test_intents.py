import mujoco as mj
import numpy as np
import pytest

from ai.intents import IntentGate, parse_intent
from simulation.twin import Twin
from simulation.verify import advance


def test_llm_cannot_issue_joint_or_unbounded_input():
    with pytest.raises(ValueError):
        parse_intent({"action": "set_motor", "arguments": {}, "ttl_ms": 100}, 0)
    with pytest.raises(ValueError):
        parse_intent({"action": "move", "arguments": {"vx": float("nan"), "vy": 0, "yaw_rate": 0}, "ttl_ms": 100}, 0)
    with pytest.raises(ValueError):
        parse_intent({"action": "stop", "arguments": {}, "ttl_ms": 10000}, 0)


def test_high_level_twist_uses_simulator_limits_and_expires():
    twin = Twin()
    advance(twin, 1)
    gate = IntentGate(twin)
    gate.offer({"action": "move", "arguments": {"vx": 0.85, "vy": 0, "yaw_rate": 0}, "ttl_ms": 100})
    assert gate.tick() == "accepted"
    assert twin.twist[0] == pytest.approx(0.3)
    advance(twin, 0.1)
    assert gate.tick() == "expired"
    assert not np.any(twin.twist)


def test_high_level_movement_is_blocked_when_fallen():
    twin = Twin()
    twin.data.qpos[twin.root_q + 3:twin.root_q + 7] = [0, 1, 0, 0]
    mj.mj_forward(twin.model, twin.data)
    gate = IntentGate(twin)
    gate.offer({"action": "move", "arguments": {"vx": 0.25, "vy": 0, "yaw_rate": 0}, "ttl_ms": 100})
    assert gate.tick() == "posture_blocked"
    assert not np.any(twin.twist)
