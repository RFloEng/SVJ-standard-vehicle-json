"""Tyre property-file signs, checked station data and aero references (v0.122)."""
import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft7Validator

from svj import referencecheck, tiremodel

REPO = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((REPO / "schema" / "svj.schema.json").read_text(encoding="utf-8"))
TEMPLATE = json.loads((REPO / "templates" / "mazda_mx5_nd2_2024.svj.json").read_text(encoding="utf-8"))
TIR = {"pressure": 200000, "reference": {"load": 4000, "pressure": 200000, "radius": 0.3},
       "pacejka": {"model": "MF52", "axis_system": "MF_TYRE", "unloaded_radius_m": 0.3,
                   "lateral": {"pCy1": 1.3, "pDy1": 1.0, "pKy1": -20, "pKy2": 1.5, "pHy1": 0.004, "pVy3": -0.1},
                   "aligning": {"qBz1": 8.0, "qCz1": 1.1, "qDz1": 0.1}}}


def _f(ts, alpha, gamma=0.0):
    return tiremodel.forces(tiremodel.params(ts), 4000, 0.0, alpha, gamma, None, 16.7)


def test_property_file_set_is_evaluated_with_the_slip_angle_negated():
    same = copy.deepcopy(TIR)
    del same["pacejka"]["axis_system"]
    for alpha, gamma in ((0.05, 0.0), (-0.08, 0.04), (0.0, 0.05)):
        mf, raw = _f(TIR, alpha, gamma), _f(same, -alpha, gamma)
        assert mf["Fy"] == pytest.approx(raw["Fy"]) and mf["Mz"] == pytest.approx(raw["Mz"])
        assert mf["Kya"] == pytest.approx(-raw["Kya"])
    assert _f(TIR, 0.05)["Fy"] > 1000                      # slip to the right: force to the left
    with pytest.raises(ValueError):
        tiremodel.to_iso_set(TIR["pacejka"])


def test_station_data_is_type_checked():
    doc = copy.deepcopy(TEMPLATE)
    ws = doc["wheel_stations"][0]
    ws["wheel"]["rim_diameter"] = -5
    ws["alignment"] = {"camber": "x"}
    ws["brake"] = {"disc": "garbage"}
    paths = {tuple(e.absolute_path)[2] for e in Draft7Validator(SCHEMA).iter_errors(doc)}
    assert {"wheel", "alignment", "brake"} <= paths


def test_unknown_references_and_degrees_are_reported():
    doc = copy.deepcopy(TEMPLATE)
    doc["wheel_stations"][0]["tire"] = {"set_ref": "nope"}
    doc["aerodynamics"]["active_systems"] = {"drs": {"component_ref": "no_such_wing"}}
    doc["aerodynamics"]["maps"]["Cd_vs_yaw"]["values"][-1]["x"] = 15.0
    errors, warnings = referencecheck.check(doc)
    assert any("set_ref 'nope'" in e for e in errors) and any("component_ref 'no_such_wing'" in e for e in errors)
    assert any("degrees" in w for w in warnings)
