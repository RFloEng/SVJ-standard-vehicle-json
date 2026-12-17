"""Selectable levels and extra parameters of the ABS and the traction control (v0.118, spec 12.4.1 / 16.4.1)."""

import copy
import json
import sys
from pathlib import Path

import jsonschema

REPO_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

from svj import referencecheck as rc   # noqa: E402
from svj import setups                  # noqa: E402

SCHEMA = json.loads((REPO_ROOT / "schema" / "svj.schema.json").read_text(encoding="utf-8"))

ABS = {"enabled": True, "type": "4_channel", "cycle_rate": 25, "min_speed": 4.17, "update_rate": 100, "active_level": 1,
       "slip_target": [0.07, 0.12],
       "levels": [{"name": "low", "slip_target": [0.10, 0.15], "intensity": 0.5},
                  {"name": "mid", "slip_target": [0.07, 0.12], "intensity": 0.35},
                  {"name": "high", "slip_target": [0.05, 0.10], "intensity": 0.25}]}
TC = {"enabled": True, "slip_threshold": 0.2, "active_level": 1, "min_speed": 1.4, "update_rate": 250,
      "reference_slip_angle": 0.07, "activation_slip_angle": 0.03, "cut_range": [0.0, 0.8], "shift_hold_time": 0.25,
      "levels": [{"slip_target": [0.25, 0.35], "intensity": 0.6, "yaw_gain": 1.0, "oversteer_gain": 0.5},
                 {"slip_target": [0.15, 0.25], "intensity": 0.4},
                 {"slip_target": [0.10, 0.15], "intensity": 0.0}]}


def doc():
    return {"brakes": {"abs": copy.deepcopy(ABS)}, "driver_controls": {"traction_control": copy.deepcopy(TC)}}


def findings(d):
    return rc.check(d)


def test_valid_levels_are_quiet():
    e, w = findings(doc())
    assert not [x for x in e + w if "level" in x or "slip" in x or "cut_range" in x]


def test_schema_accepts_and_rejects():
    brakes = SCHEMA["properties"]["brakes"]["properties"]["abs"]
    tc = SCHEMA["properties"]["driver_controls"]["properties"]["traction_control"]
    jsonschema.validate(ABS, brakes)
    jsonschema.validate(TC, tc)
    bad = copy.deepcopy(ABS)
    bad["levels"][0]["intensity"] = 1.5
    assert list(jsonschema.Draft7Validator(brakes).iter_errors(bad))
    bad = copy.deepcopy(TC)
    bad["cut_range"] = [0.0, 8.0]
    assert list(jsonschema.Draft7Validator(tc).iter_errors(bad))
    bad = copy.deepcopy(ABS)
    bad["active_level"] = -1
    assert list(jsonschema.Draft7Validator(brakes).iter_errors(bad))


def test_active_level_out_of_range_is_an_error():
    d = doc()
    d["brakes"]["abs"]["active_level"] = 3
    e, _ = findings(d)
    assert any("brakes.abs.active_level" in x for x in e)


def test_active_level_without_levels_is_an_error():
    d = doc()
    del d["driver_controls"]["traction_control"]["levels"]
    e, _ = findings(d)
    assert any("traction_control.active_level" in x for x in e)


def test_inverted_windows_are_errors():
    d = doc()
    d["brakes"]["abs"]["levels"][2]["slip_target"] = [0.2, 0.1]
    d["driver_controls"]["traction_control"]["cut_range"] = [0.9, 0.1]
    e, _ = findings(d)
    assert any("levels[2].slip_target" in x for x in e) and any("cut_range" in x for x in e)


def test_values_must_follow_the_active_level():
    d = doc()
    d["brakes"]["abs"]["slip_target"] = [0.10, 0.15]
    d["driver_controls"]["traction_control"]["slip_threshold"] = 0.5
    _, w = findings(d)
    assert any("brakes.abs: slip_target" in x for x in w)
    assert any("slip_threshold 0.5" in x for x in w)


def test_a_setup_selects_the_level():
    d = doc()
    d["_metadata"] = {"specification": "SVJ", "version": "0.118"}
    d["adjustments"] = [{"id": "abs_level", "path": "brakes.abs.active_level", "values": [0, 1, 2], "labels": ["low", "mid", "high"]}]
    d["setups"] = [{"id": "wet", "set": {"brakes.abs.active_level": 0}}]
    e, _ = setups.check(d)
    assert not e
    assert setups.apply_setup(d, "wet")["brakes"]["abs"]["active_level"] == 0


def test_integer_valued_float_index_is_accepted():
    d = doc()
    d["brakes"]["abs"]["active_level"] = 1.0
    e, _ = findings(d)
    assert not any("active_level" in x for x in e)
