"""Loop closure on the rear axles that used to fail (S16) and the motion-ratio check against the geometry (S13)."""

import copy
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

from svj import loopsolver as ls   # noqa: E402


def load(rel):
    return json.loads((REPO_ROOT / rel).read_text(encoding="utf-8"))


@pytest.mark.parametrize("rel", ["examples/alfa_romeo_75_de_dion.svj.json", "examples/skeleton_ff_macpherson_torsion.svj.json"])
@pytest.mark.parametrize("travel", [0.02, -0.02, 0.05])
def test_rear_axle_closes_in_heave(rel, travel):
    r = ls.solve(load(rel), travel={"RL": travel, "RR": travel})
    assert r["converged"], r["residual"]


@pytest.mark.parametrize("travel", [{"RL": 0.03}, {"RL": 0.03, "RR": -0.03}])
def test_de_dion_closes_with_one_wheel_and_in_roll(travel):
    assert ls.solve(load("examples/alfa_romeo_75_de_dion.svj.json"), travel=travel)["converged"]


def test_de_dion_has_a_watts_bellcrank():
    d = load("examples/alfa_romeo_75_de_dion.svj.json")
    joints = {c["id"]: c for c in d["constraints"] if c.get("type") == "joint"}
    assert joints["hinge_watts_bellcrank"]["joint_type"] == "revolute"
    assert joints["ball_watts_link_rl_inboard"]["body_a"] == joints["ball_watts_link_rr_inboard"]["body_a"] == "watts_bellcrank"


def test_motion_ratio_warning_names_the_element():
    d = load("templates/mazda_mx5_nd2_2024.svj.json")
    solved = ls.motion_ratios(d)
    assert solved["spring_fl"][0] == "FL" and 0.5 < solved["spring_fl"][1] < 1.0
    assert any("spring_fl" in w and "0.900" in w for w in ls.check_motion_ratios(d))


def test_motion_ratio_matching_the_geometry_is_quiet():
    d = copy.deepcopy(load("templates/mazda_mx5_nd2_2024.svj.json"))
    solved = ls.motion_ratios(d)
    for c in d["constraints"]:
        if c.get("id") in solved and "x_converted_from_wheel_rate" in c:
            c["x_converted_from_wheel_rate"]["motion_ratio"] = solved[c["id"]][1]
    assert ls.check_motion_ratios(d) == []
