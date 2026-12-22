"""Validator and schema corrections (v0.122.1)."""
import copy
import json
from pathlib import Path

from jsonschema import Draft7Validator

from svj import hygiene, multiaxle
from svj.validator import validate_findings

REPO = Path(__file__).resolve().parents[2]
SCHEMA = json.loads((REPO / "schema" / "svj.schema.json").read_text(encoding="utf-8"))
TEMPLATE = json.loads((REPO / "templates" / "mazda_mx5_nd2_2024.svj.json").read_text(encoding="utf-8"))


def test_hygiene_reports_what_the_schema_lets_through():
    doc = copy.deepcopy(TEMPLATE)
    assert hygiene.check(doc) == ([], [])
    doc["chasis"] = doc.pop("chassis")
    doc["_metadata"]["units"] = "millimeters"
    doc["powertrain"]["x_note"] = float("nan")
    doc["assets"] = {"meshes": [{"id": "m", "uri": "../elsewhere.glb"}]}
    errors, warnings = hygiene.check(doc)
    assert any("NaN" in e for e in errors) and any("relative path" in e for e in errors)
    assert any("did you mean 'chassis'" in w for w in warnings) and any("millimeters" in w for w in warnings)


def test_reserved_body_id_is_an_error_in_the_library():
    doc = copy.deepcopy(TEMPLATE)
    doc["chassis"].setdefault("mass_bodies", []).append({"id": "ground", "mass": 1.0})
    errors, _ = validate_findings(doc, schema=SCHEMA)
    assert any("reserved body id" in e for e in errors)


def test_axles_without_stations_are_referencable():
    doc = {"axles": [{"id": "A1"}, {"id": "A2"}], "powertrain": {"differentials": [{"id": "d", "axle_ref": "A2"}]}}
    assert not [e for e in multiaxle.check(doc)[0] if "axle_ref" in e]
    doc["powertrain"]["differentials"][0]["axle_ref"] = "A3"
    assert [e for e in multiaxle.check(doc)[0] if "axle_ref" in e]


def test_schema_accepts_extensions_and_a_rate_curve_alone():
    doc = copy.deepcopy(TEMPLATE)
    doc["vehicle_info"]["x_note"] = "kept"
    assert not list(Draft7Validator(SCHEMA).iter_errors(doc))
    spring = {"$ref": "#/definitions/spring_obj", "definitions": SCHEMA["definitions"]}
    assert not list(Draft7Validator(spring).iter_errors({"type": "coil", "rate_curve": [[0, 0], [0.1, 3000]]}))
    assert list(Draft7Validator(spring).iter_errors({"type": "coil"}))
