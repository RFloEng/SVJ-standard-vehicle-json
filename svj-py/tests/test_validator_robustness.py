"""A bad value must be a finding, never a traceback; modular files are checked as the file they stand for."""
import copy
import json
import subprocess
import sys
from pathlib import Path

from svj.safecheck import guarded

REPO = Path(__file__).resolve().parents[2]
TEMPLATE = REPO / "templates" / "mazda_mx5_nd2_2024.svj.json"


def _validate(path):
    r = subprocess.run([sys.executable, str(REPO / "tools" / "validate.py"), str(path)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout + r.stderr


def test_guarded_turns_a_crash_into_an_error():
    errors, warnings = guarded("x", lambda d: d["missing"])({})
    assert "internal error in the x check" in errors[0] and warnings == []


def test_unresolved_marker_and_text_multiplicity_do_not_crash(tmp_path):
    doc = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    for name, change in (("marker", lambda w: w.__setitem__("wheel_center_marker", "nope")),
                         ("mult", lambda w: w["wheel"].__setitem__("multiplicity", "2"))):
        d = copy.deepcopy(doc)
        change(d["wheel_stations"][0])
        p = tmp_path / f"{name}.svj.json"
        p.write_text(json.dumps(d), encoding="utf-8")
        code, out = _validate(p)
        assert code == 1 and "Traceback" not in out and "ERROR" in out


def test_modular_file_is_resolved_before_checking(tmp_path):
    chassis = {"mass_total": 1000, "wheelbase": 2.5, "track_front": 1.5, "track_rear": 1.5, "center_of_gravity": [-1.2, 0, 0.5]}
    (tmp_path / "c.json").write_text(json.dumps(chassis), encoding="utf-8")
    p = tmp_path / "m.svj.json"
    p.write_text(json.dumps({"_metadata": {"specification": "SVJ", "version": "0.120", "coordinate_system": "ISO_8855", "units": "SI"},
                             "chassis": {"$ref": "./c.json"}}), encoding="utf-8")
    code, out = _validate(p)
    assert code == 0, out
