"""svj.load(): UTF-8, errors apart from warnings, the schema shipped with the package."""
import json
import shutil
from pathlib import Path

import pytest

import svj
from svj.errors import SVJValidationError
from svj.validator import validate, validate_findings, bundled_schema_path

REPO = Path(__file__).resolve().parents[2]
EXAMPLES = REPO / "examples"
TEMPLATE = REPO / "templates" / "mazda_mx5_nd2_2024.svj.json"


def test_load_reads_utf8_whatever_the_system_encoding(monkeypatch):
    import builtins
    real_open = builtins.open

    def cp1252_open(file, mode="r", *a, **kw):          # what a Windows machine does without an explicit encoding
        if "b" not in mode and "encoding" not in kw and len(a) < 2:
            kw["encoding"] = "cp1252"
        return real_open(file, mode, *a, **kw)

    monkeypatch.setattr(builtins, "open", cp1252_open)
    f = EXAMPLES / "skeleton_4wd_solid_axle.svj.json"
    expected = json.loads(f.read_bytes().decode("utf-8"))
    assert expected != {} and any(ord(c) > 127 for c in f.read_bytes().decode("utf-8"))
    assert svj.load(f, validate_on_load=False).data == expected


def test_save_writes_utf8_and_round_trips(tmp_path):
    v = svj.loads(json.dumps({"_metadata": {"description": "→ ≠ é"}}))
    out = tmp_path / "v.svj.json"
    v.save(out)
    assert "→ ≠ é" in out.read_bytes().decode("utf-8")
    assert svj.load(out, validate_on_load=False).data == v.data


@pytest.mark.parametrize("name", [
    "chrono_generic_double_wishbones", "chrono_hmmwv_4wd", "chrono_hmmwv_17_bodies",
    "chrono_suv_patrol", "skeleton_ff_recirculating_ball"])
def test_files_with_only_warnings_load(name):
    v = svj.load(EXAMPLES / f"{name}.svj.json")
    assert v.warnings                                    # the findings are kept, not raised


def test_every_shipped_vehicle_loads_by_default():
    for f in sorted(EXAMPLES.glob("*.svj.json")) + sorted((REPO / "templates").glob("*.svj.json")):
        svj.load(f)


def test_findings_split_errors_from_warnings():
    d = json.loads((EXAMPLES / "chrono_suv_patrol.svj.json").read_text(encoding="utf-8"))
    errors, warnings = validate_findings(d, schema_path=bundled_schema_path())
    assert errors == [] and warnings
    assert validate(d, schema_path=bundled_schema_path()) == errors + warnings      # the flat list is unchanged


def test_a_schema_error_still_raises(tmp_path):
    d = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    d["_metadata"]["version"] = "9.9"
    p = tmp_path / "bad.svj.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    with pytest.raises(SVJValidationError) as e:
        svj.load(p)
    assert any(x.startswith("schema:") for x in e.value.errors)


def test_the_bundled_schema_validates_a_file_outside_the_repository(tmp_path):
    p = tmp_path / "elsewhere.svj.json"            # no schema anywhere near: the copy in the package is used
    d = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    p.write_text(json.dumps(d), encoding="utf-8")
    svj.load(p)
    d["chassis"]["mass_total"] = "heavy"
    p.write_text(json.dumps(d), encoding="utf-8")
    with pytest.raises(SVJValidationError):
        svj.load(p)
    with pytest.raises(SVJValidationError):
        svj.loads(json.dumps(d), validate_on_load=True)


def test_the_bundled_schema_is_the_repository_schema():
    assert bundled_schema_path().read_bytes().replace(b"\r\n", b"\n") == \
        (REPO / "schema" / "svj.schema.json").read_bytes().replace(b"\r\n", b"\n")
