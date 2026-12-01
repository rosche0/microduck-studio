import pytest

from simulation.twin import Twin
from simulation.verify_gait import SPEEDS_MPS, failures, walk


@pytest.mark.parametrize("target", SPEEDS_MPS)
def test_studio_straight_gait_tracks_and_loads_both_feet_from_reset(target):
    twin = Twin(home_pose="250mm")
    result = walk(twin, target, balance_s=0.0)
    assert not failures(result), result


def test_manual_twist_stop_and_torque_cut_bypass_tracking():
    twin = Twin(home_pose="250mm")
    twin.command((0.15, 0.0, 0.0))
    twin.step()
    assert twin.state()["policy_twist"][0] > 0.15

    manual = (0.15, 0.08, 0.25)
    twin.command(manual)
    twin.step()
    assert twin.state()["requested_twist"] == list(manual)
    assert twin.state()["policy_twist"] == pytest.approx(manual)

    twin.command()
    twin.step()
    assert twin.state()["policy_twist"] == [0, 0, 0]
    twin.command((0.25, 0.0, 0.0))
    twin.step()
    assert twin.state()["policy_twist"][0] > 0.25
    twin.cut_torque()
    twin.step()
    assert twin.state()["policy_twist"] == [0, 0, 0]
    assert not twin.data.ctrl.any()


def test_studio_maneuver_uses_signed_input_and_stops_cleanly():
    twin = Twin(home_pose="250mm")
    twin.command((0, 0, 0.60))
    twin.step()
    assert twin.state()["requested_twist"] == [0, 0, 0.6]
    assert twin.state()["policy_twist"][2] > 1.3
    twin.command((0, 0, -0.60))
    twin.step()
    assert twin.state()["policy_twist"][2] < -1.1
    twin.command()
    twin.step()
    assert twin.state()["policy_twist"] == [0, 0, 0]
