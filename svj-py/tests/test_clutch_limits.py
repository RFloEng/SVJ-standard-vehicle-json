"""Clutch torque capacity (spec 10.4.2) and driver limits (spec 16.6), v0.120."""

import copy
import json
import sys
from pathlib import Path

import jsonschema

REPO_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

from svj import powertrain as pw   # noqa: E402

SCHEMA = json.loads((REPO_ROOT / "schema" / "svj.schema.json").read_text(encoding="utf-8"))
CLUTCH = {"type": "single_plate", "max_torque": 300, "engagement_point": 0.5, "engagement_point_basis": "half_capacity",
          "torque_capacity": [[0.0, 300], [0.2, 290], [0.5, 150], [0.7, 0], [1.0, 0]]}


def doc(clutch=None, peak=200):
    return {"powertrain": {"engine": {"torque_curve": [[1000, 150], [4000, peak]]}, "clutch": copy.deepcopy(clutch or CLUTCH)}}


def warns(d):
    return pw.check(d)[1]


def test_valid_capacity_is_quiet():
    assert not [w for w in warns(doc()) if "clutch" in w]


def test_capacity_checks():
    c = copy.deepcopy(CLUTCH)
    c["torque_capacity"] = [[0.0, 200], [0.5, 100], [0.4, 50]]
    assert any("ascending" in w for w in warns(doc(c)))
    c["torque_capacity"] = [[0.0, 100], [0.5, 200], [1.0, 0]]
    assert any("must not increase" in w for w in warns(doc(c)))
    c = copy.deepcopy(CLUTCH)
    c["max_torque"] = 500
    assert any("peaks at 300" in w for w in warns(doc(c)))
    assert any("slips at full load" in w for w in warns(doc(peak=400)))
    c = copy.deepcopy(CLUTCH)
    del c["engagement_point"]
    assert any("engagement_point_basis" in w for w in warns(doc(c)))


def test_schema():
    clutch = SCHEMA["properties"]["powertrain"]["properties"]["clutch"]
    jsonschema.validate(CLUTCH, clutch)
    bad = dict(CLUTCH, engagement_point_basis="pedal")
    assert list(jsonschema.Draft7Validator(clutch).iter_errors(bad))
    limits = SCHEMA["properties"]["driver_controls"]["properties"]["driver_limits"]
    jsonschema.validate({"brake_pedal_force": 600, "steering_wheel_rate": 12.0, "pedal_rate": 5}, limits)
    assert list(jsonschema.Draft7Validator(limits).iter_errors({"brake_pedal_force": 0}))
