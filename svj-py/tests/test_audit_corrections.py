"""Behaviour fixed in v0.120.1."""
import copy
from pathlib import Path

from svj import referencecheck, scripts, tiremodel

REPO = Path(__file__).resolve().parents[2]
SET = {"pressure": 200000, "reference": {"load": 4000, "pressure": 200000, "radius": 0.3},
       "pacejka": {"model": "MF52", "reference_load_N": 4000, "unloaded_radius_m": 0.3,
                   "lateral": {"pCy1": 1.3, "pDy1": 1.0, "pKy1": -20, "pKy2": 1.5},
                   "longitudinal": {"pCx1": 1.6, "pDx1": 1.1, "pKx1": 22}}}


def _fy(ts):
    return tiremodel.forces(tiremodel.params(ts, {}), 4000, 0.0, 0.05, 0.0, 200000, 16.7)["Fy"]


def test_mf52_without_pky4_uses_two():
    explicit = copy.deepcopy(SET)
    explicit["pacejka"]["lateral"]["pKy4"] = 2.0
    assert abs(_fy(SET)) > 1000 and _fy(SET) == _fy(explicit)


def test_a_set_without_cornering_stiffness_is_warned_about():
    ts = copy.deepcopy(SET)
    del ts["pacejka"]["lateral"]["pKy2"]
    _e, warnings = referencecheck.check({"tires": {"sets": {"a": ts}}})
    assert any("cornering stiffness is zero" in w for w in warnings)


def test_omitted_script_outputs_compare_with_their_neutral_value():
    assert scripts._compare({"throttle_limit": 1}, {}, 1e-9) == []
    assert scripts._compare({"throttle_limit": 0}, {}, 1e-9) != []
    assert scripts._compare({"engine_torque_cut": 0}, {}, 1e-9) == []
    assert scripts._compare({"rev_limit": 7000}, {}, 1e-9) != []
