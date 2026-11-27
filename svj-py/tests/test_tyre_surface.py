"""The surface a tyre was fitted on and its class (spec §11.5)."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "svj-py"))
import tire_model  # noqa: E402
from svj import tiremodel  # noqa: E402

SCHEMA = json.loads((ROOT / "schema" / "svj.schema.json").read_text(encoding="utf-8"))
TYRE = SCHEMA["definitions"]["tire_set"]
GRAVEL = {"class": "gravel", "mf_scaling": {"LMUX": 0.6, "LMUY": 0.65, "LKX": 0.6, "LKY": 0.65},
          "by_tyre_class": {"gravel": {"mf_scaling": {"LMUX": 0.76, "LMUY": 0.72}}}}
PACEJKA = {"model": "MF52", "lateral": {"pCy1": 1.3, "pDy1": 1.0, "pKy1": -20.0, "pKy2": 1.5, "pKy4": 2.0},
           "longitudinal": {"pCx1": 1.6, "pDx1": 1.1, "pKx1": 20.0}, "scaling": {"LMUX": 1.1}}


def tyre(surface=None):
    out = {"tyre_class": "gravel", "reference": {"load": 4000}, "pacejka": PACEJKA}
    if surface is not None:
        out["reference"]["surface"] = surface
    return out


def schema_ok(value):
    jsonschema = pytest.importorskip("jsonschema")
    return jsonschema.Draft7Validator(TYRE).is_valid(value)


def test_the_class_list_is_the_shared_one():
    shared = json.loads((ROOT / "schema" / "tyre-classes.schema.json").read_text(encoding="utf-8"))["enum"]
    assert TYRE["properties"]["tyre_class"]["enum"] == shared


def test_the_three_forms_in_the_schema():
    inline = {"stj_class": "gravel", "mf_scaling": {"LMUX": 0.76}, "_est": True}
    pointer = {"uri": "stage.stj.json", "surface": "gravel_hardpack"}
    for good in ("STJ-REF", inline, pointer):
        assert schema_ok(tyre(good)), good
    for bad in ("stj-ref", {"uri": "stage.stj.json"}, {**pointer, "mf_scaling": {}}):
        assert not schema_ok(tyre(bad)), bad
    assert not schema_ok({**tyre(), "tyre_class": "road_summer"})


@pytest.mark.parametrize("module", [tire_model, tiremodel])
def test_the_worked_example_of_the_stj_spec(module):
    t = tyre({"mf_scaling": {"LMUX": 0.76, "LMUY": 0.72}})
    p = module.on_surface(module.params(t), t, module.surface_factors(GRAVEL, "gravel"))
    got = {k: p.lam[k] for k in ("LMUX", "LMUY", "LKX", "LKY")}
    assert got == pytest.approx({"LMUX": 1.1, "LMUY": 1.0, "LKX": 0.6, "LKY": 0.65})
    assert module.params(t).lam["LKX"] == 1.0                    # the tyre's own parameters are not changed


@pytest.mark.parametrize("module", [tire_model, tiremodel])
def test_without_a_fitting_surface_the_tyre_describes_stj_ref(module):
    for t in (tyre(), tyre("STJ-REF")):
        p = module.on_surface(module.params(t), t, {"LMUY": 0.5})
        assert (p.lam["LMUX"], p.lam["LMUY"]) == pytest.approx((1.1, 0.5))


@pytest.mark.parametrize("module", [tire_model, tiremodel])
def test_a_pointer_reads_the_surface_as_the_tyre_class_sees_it(module, tmp_path):
    (tmp_path / "stage.stj.json").write_text(json.dumps({"surfaces": {"library": {"g": GRAVEL}}}), encoding="utf-8")
    t = tyre({"uri": "stage.stj.json", "surface": "g"})
    assert module.fitted_on(t, tmp_path) == {"LMUX": 0.76, "LMUY": 0.72, "LKX": 0.6, "LKY": 0.65}
    assert module.fitted_on({**t, "tyre_class": "road"}, tmp_path)["LMUX"] == 0.6
    with pytest.raises(ValueError):
        module.fitted_on(tyre({"uri": "stage.stj.json", "surface": "none"}), tmp_path)
    with pytest.raises(ValueError):
        module.load_surface(tmp_path / "stage.usda", "g")
    with pytest.raises(ValueError):
        module.fitted_on(tyre("asphalt"))


def test_absolute_mu_of_a_track_replaces_the_grip_factors(tmp_path):
    doc = {"surfaces": {"reference_mu": {"gravel": {"peak": 1.6}},
                        "library": {"g": {"mf_scaling": {"LKX": 0.6}, "by_tyre_class": {"gravel": {"mu": {"peak": 0.8}}}}}}}
    (tmp_path / "t.stj.json").write_text(json.dumps(doc), encoding="utf-8")
    assert tire_model.load_surface(tmp_path / "t.stj.json", "g", "gravel") == {"LKX": 0.6, "LMUX": 0.5, "LMUY": 0.5}
