"""Rules added in v0.121."""
import copy
import json
from pathlib import Path

import pytest

from svj import tiremodel
from svj.assemble import assemble, combination_from_file
from svj.antirollbar import anti_roll_bar

REPO = Path(__file__).resolve().parents[2]
EXAMPLES = REPO / "examples"


def test_a_unit_keeps_its_own_tyres_in_a_combination():
    comb = combination_from_file(str(EXAMPLES / "attachments" / "tractor_semi_trailer.svj-combination.json"))
    units = {u["id"]: u for u in comb["units"]}
    trailer = next(u for u in comb["units"] if not u.get("root"))
    for u in units.values():                                       # both units call their set "drive"
        u["doc"].setdefault("tires", {})["sets"] = {"drive": {"description": u["id"]}}
        for st in u["doc"]["wheel_stations"]:
            st["tire"] = {"set_ref": "drive"}
    doc, _ = assemble(comb)
    key = f"{trailer['id']}.drive"
    assert doc["tires"]["sets"][key]["description"] == trailer["id"]
    refs = {st["tire"]["set_ref"] for st in doc["wheel_stations"] if st["id"].startswith(trailer["id"] + ".")}
    assert refs == {key}


def test_default_inflation_is_the_sets_pressure():
    ts = {"pressure": 180000, "reference": {"load": 4000, "pressure": 220000, "radius": 0.3},
          "pacejka": {"model": "MF52", "unloaded_radius_m": 0.3, "lateral": {"pCy1": 1.3, "pDy1": 1.0, "pKy1": -20, "pKy2": 1.5, "pPy1": 0.5}}}
    p = tiremodel.params(ts)
    fy = lambda pressure: tiremodel.forces(p, 4000, 0.0, 0.05, 0.0, pressure, 16.7)["Fy"]
    assert fy(None) == fy(180000) != fy(220000)


def test_generated_anti_roll_bar_says_what_models_it():
    r = anti_roll_bar(dict(id="arb", x=-1.6, z=0.25, y_mount=0.45, y_lever=0.35, lever_x=-0.2, diameter=0.02,
                           arm_l="a", arm_r="b", link_l=[-1.8, 0.35, 0.1], link_r=[-1.8, -0.35, 0.1]))
    e = r["anti_roll_bar"]
    assert e["modelled_by"] == ["torsion_arb"]
    assert e["wheel_rate_equiv"] == pytest.approx(2 * e["bar_rate"] / e["lever_length"] ** 2, rel=1e-5)


def test_a_newer_version_is_accepted_by_the_schema():
    from jsonschema import Draft7Validator
    schema = json.loads((REPO / "schema" / "svj.schema.json").read_text(encoding="utf-8"))
    doc = json.loads((REPO / "templates" / "mazda_mx5_nd2_2024.svj.json").read_text(encoding="utf-8"))
    for version, ok in (("0.130", True), ("0.121.4", True), ("1.0", False), ("latest", False)):
        d = copy.deepcopy(doc)
        d["_metadata"]["version"] = version
        assert (not list(Draft7Validator(schema).iter_errors(d))) is ok, version
