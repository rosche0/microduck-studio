import numpy as np
import pytest

from mechanical.export_reference import record
from mechanical.verify_home import measure_pose
from simulation.policies import PolicyBank
from simulation.twin import Twin


@pytest.mark.parametrize("scene", ["piano", "becco"])
def test_home_250_is_a_grounded_posture_with_original_parts(scene):
    bank = PolicyBank()
    alpha = Twin(scene, bank=bank)
    home = Twin(scene, bank=bank, home_pose="250mm")
    original, corrected = measure_pose(alpha), measure_pose(home)
    assert original["size_xyz_mm"][2] == pytest.approx(271.616, abs=0.002)
    assert corrected["size_xyz_mm"][2] == pytest.approx(250, abs=0.01)
    assert corrected["floor_to_top_mm"] == pytest.approx(250, abs=0.01)
    assert abs(corrected["lowest_sole_to_floor_mm"]) < 0.01
    assert corrected["self_contacts"] == 0
    assert corrected["sagittal_com_offset_from_foot_sites_mm"] == pytest.approx(
        original["sagittal_com_offset_from_foot_sites_mm"], abs=0.01,
    )
    np.testing.assert_array_equal(alpha.model.mesh_vert, home.model.mesh_vert)
    np.testing.assert_array_equal(alpha.model.body_mass, home.model.body_mass)
    np.testing.assert_array_equal(alpha.home, home.home)
    for foot in ("left_foot", "right_foot"):
        np.testing.assert_allclose(alpha.data.site(foot).xmat, home.data.site(foot).xmat, atol=1e-8)
    assert record(home)["bounds_mm"][1][2] == pytest.approx(250, abs=0.01)

    for _ in range(150):
        home.step()
        assert home.state()["upright"] > 0.95
    assert measure_pose(home)["floor_contacts"] > 0
    home.reset()
    assert measure_pose(home)["floor_to_top_mm"] == pytest.approx(250, abs=0.01)
