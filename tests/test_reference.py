import mujoco as mj
import numpy as np
import pytest

from mechanical.export_reference import record
from models.sources import verify
from simulation.duck_world import DuckWorld
from simulation.policies import CONTROL_HZ, PolicyBank
from simulation.twin import PHYSICS_DT, SUBSTEPS, Twin
from simulation.verify import advance, kinematics


@pytest.fixture(scope="module")
def bank():
    return PolicyBank()


@pytest.fixture
def twin(bank):
    return Twin(bank=bank)


def test_source_integrity():
    verify()


def test_all_official_policy_graphs_use_the_runtime_contract(bank, twin):
    initial = twin.observation()
    advance(twin, 0.5)
    observed = twin.observation()
    assert initial.shape == observed.shape == (61,)
    assert len(bank.metadata) == 10
    for policy in bank.metadata:
        first = bank.action(policy, initial)
        next_action = bank.action(policy, observed)
        assert first.shape == next_action.shape == (14,)
        assert np.isfinite(first).all() and np.isfinite(next_action).all()
        assert not np.allclose(first, next_action)


def test_published_geometry_and_com(twin):
    physical = twin.measure()
    assert physical["mass_kg"] == pytest.approx(0.73724318, abs=1e-8)
    assert physical["aabb_size_m"] == pytest.approx([0.122690, 0.142057, 0.271616], abs=2e-6)
    assert physical["visual_mesh_instances"] == 70
    assert len(physical["actuators"]) == physical["passive_backlash_hinges"] == 14
    assert physical["center_of_mass_m"] == pytest.approx(twin.state()["center_of_mass_m"], abs=1e-8)
    raw = record(twin)
    assert len(raw["parts"]) == physical["visual_mesh_instances"]


def test_cinematics_against_robotd_fixture(twin):
    report = kinematics(twin)
    assert report["samples"] == 64
    errors = report["difference_vs_robotd_fixture_mm"]
    assert errors["left_foot"]["max"] < 0.1
    assert errors["right_foot"]["max"] < 0.1
    assert errors["head_camera"]["max"] < 4.0
    assert errors["tof"]["max"] < 1.0


def test_bam_motion_in_real_physics_and_torque_cut(twin):
    initial = advance(twin, 1.5)[-1]
    twin.command((0.25, 0.0, 0.0))
    after = advance(twin, 5)[-1]
    assert after["xyz_m"][0] - initial["xyz_m"][0] > 0.30
    assert after["time_s"] == pytest.approx(6.5)
    assert after["upright"] > 0.95
    assert after["positive_mechanical_work_j"] > 0
    assert after["negative_mechanical_work_j"] < 0
    valid_torque = twin.model.actuator_forcerange[:, 1].max()
    assert 0.10 < twin.peak_torque <= valid_torque
    twin.cut_torque()
    twin.step()
    assert np.all(twin.data.ctrl == 0)
    assert np.all(twin.data.actuator_force == 0)


def test_sit_then_stand_runs_same_policy(twin):
    advance(twin, 1.5)
    twin.trigger("alpha_sitstand")
    sitting = advance(twin, 4)[-1]
    assert sitting["xyz_m"][2] < 0.075
    assert sitting["policy"] == "alpha_sitstand"
    twin.trigger("alpha_sitstand")
    standing = advance(twin, 4)[-1]
    assert standing["xyz_m"][2] > 0.10
    assert standing["policy"] == twin.gait


def test_mouth_derived_preserves_reference_and_runs_fifteenth_motor(bank, twin):
    variant = Twin("becco", bank=bank)
    assert variant.motor_names[9] == "mouth"
    assert variant.names == twin.names
    assert len(variant.motor_names) == 15
    np.testing.assert_array_equal(variant.observation(), twin.observation())
    base, derived = twin.measure(), variant.measure()
    assert derived["mass_kg"] == pytest.approx(base["mass_kg"], abs=1e-10)
    assert derived["center_of_mass_m"] == pytest.approx(base["center_of_mass_m"], abs=1e-9)
    variant.command_mouth(1.0)
    opened = advance(variant, 2)[-1]["joint_rad"][9]
    variant.command_mouth(0.0)
    closed = advance(variant, 2)[-1]["joint_rad"][9]
    assert np.degrees(opened) > 27
    assert np.degrees(closed) < -3
    assert variant.state()["upright"] > 0.95
    assert variant.bank.action(variant.gait, variant.observation()).shape == (14,)


def test_sensors_report_physical_state(bank):
    apartment = Twin("appartamento", bank=bank)
    advance(apartment, 0.5)
    d0, s0 = apartment.tof.frame(apartment.data)
    assert len(d0) == len(s0) == 64 and s0.count(5) >= 1
    assert all(0 <= distance <= 4100 for distance in d0)
    apartment.data.qpos[apartment.motor_q[apartment.motor_names.index("head_yaw")]] = 0.7
    mj.mj_forward(apartment.model, apartment.data)
    d1, _ = apartment.tof.frame(apartment.data)
    assert np.mean(np.abs(np.subtract(d0, d1))) > 25
    assert all(np.isfinite(values).all() for sensor in apartment.imu().values() for values in sensor.values())


@pytest.mark.parametrize("shared", (False, True))
def test_physics_accepts_a_late_tick_and_rejects_a_clock_reset(bank, shared):
    if shared:
        world = DuckWorld(2, bank)
        twin = world.actors[0]
        step = lambda: world.step(((None, None), (None, None)))
        actors = world.actors
    else:
        twin = Twin("becco", bank=bank)
        step = twin.step
        actors = (twin,)
    tick = 282_234
    # Recreate the accumulated clock immediately before the previous guard tripped.
    clock = 0.
    for _ in range(tick * SUBSTEPS):
        clock += PHYSICS_DT
    twin.data.time = clock
    for actor in actors:
        actor.tick_count = tick
        actor.bam.last_ts = clock
    for _ in range(25):
        step()
    assert twin.data.time == pytest.approx(clock + 25 / CONTROL_HZ, abs=1e-8)
    assert abs(twin.data.time - twin.tick_count / CONTROL_HZ) > 1e-7
    assert all(actor.torque for actor in actors)

    started = twin.data.time
    mj.mj_resetData(twin.model, twin.data)
    with pytest.raises(FloatingPointError, match="perdita di stato o di tempo"):
        twin.check_physics(started)
    assert not twin.torque
