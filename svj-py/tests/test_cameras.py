"""cameras[] (spec section 31): the checks, the template, and the Chrono Driver Position mapping."""
import copy
import json
import math
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))

from svj import cameras as cam                  # noqa: E402
from svj import chronoconvert as cc             # noqa: E402


def doc():
    return {"steering": {"steering_wheel": {"position": [-0.95, 0.37, 0.74]}},
            "chassis": {"mass_bodies": [{"id": "cab"}]},
            "cameras": [{"id": "driver", "kind": "driver", "position": [-1.45, 0.37, 0.96]},
                        {"id": "hood", "kind": "hood", "position": [0.55, 0, 0.88], "orientation": [0, 0, 0, 1], "fov": 1.2},
                        {"id": "chase", "kind": "chase", "chase": {"distance": 6, "height": 2, "look_ahead": 4}}]}


def findings(d):
    e, w = cam.check(d)
    return e, w


def test_a_valid_set_has_no_findings_and_a_driver_default():
    d = doc()
    assert findings(d) == ([], [])
    assert cam.default_camera(d)["id"] == "driver"
    d["cameras"][1]["default"] = True
    assert cam.default_camera(d)["id"] == "hood"


def test_no_cameras_is_fine():
    assert cam.check({}) == ([], [])


@pytest.mark.parametrize("edit, text", [
    (lambda d: d["cameras"][1].update(id="driver"), "duplicate camera id"),
    (lambda d: d["cameras"][1].update(body="nope"), "is not 'chassis'"),
    (lambda d: d["cameras"][1].pop("position"), "position is required"),
    (lambda d: d["cameras"][1].update(position=[1, 2]), "three numbers"),
    (lambda d: d["cameras"][1].update(orientation=[1, 0, 0]), "quaternion"),
    (lambda d: d["cameras"][2].pop("chase"), "chase.distance"),
    (lambda d: [d["cameras"][0].update(default=True), d["cameras"][1].update(default=True)], "more than one camera is the default"),
])
def test_errors(edit, text):
    d = doc()
    edit(d)
    e, _ = cam.check(d)
    assert any(text in m for m in e), e


@pytest.mark.parametrize("edit, text", [
    (lambda d: d["cameras"][1].update(orientation=[0, 0, 0, 2]), "not a unit quaternion"),
    (lambda d: d["cameras"][1].update(position=[40, 0, 1]), "from the vehicle origin"),
    (lambda d: d["cameras"][0].update(position=[-1.45, 0.37, 2.5]), "from the steering wheel hub"),
    (lambda d: d["cameras"][0].update(position=[-0.5, 0.37, 0.96]), "ahead of the steering wheel"),
    (lambda d: d["cameras"].append({"id": "d2", "kind": "driver", "position": [-1.4, 0.37, 0.96]}), "more than one driver camera"),
    (lambda d: d["cameras"][2].update(position=[0, 0, 1]), "its position is ignored"),
])
def test_warnings(edit, text):
    d = doc()
    edit(d)
    e, w = cam.check(d)
    assert not e and any(text in m for m in w), (e, w)


def test_a_camera_on_a_moving_body_is_not_checked_against_the_wheel():
    d = doc()
    d["cameras"][0].update(body="cab", position=[2.0, 0.37, 2.5])
    assert cam.check(d) == ([], [])


def test_the_template_has_cameras_and_validates():
    t = json.loads((REPO / "templates" / "mazda_mx5_nd2_2024.svj.json").read_text(encoding="utf-8"))
    assert [c["id"] for c in t["cameras"]] == ["driver", "hood", "chase"]
    assert cam.check(t) == ([], [])


def test_the_schema_rejects_a_bad_camera():
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads((REPO / "schema" / "svj.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft7Validator(schema)
    good = {"_metadata": {"specification": "SVJ", "version": "0.117", "coordinate_system": "ISO_8855", "units": "SI"}, "cameras": [{"id": "d", "kind": "driver", "position": [0, 0, 1], "fov": 1.0}]}
    assert not list(v.iter_errors(good))
    for bad in ({"id": "d", "kind": "periscope"}, {"id": "d", "kind": "driver", "fov": 4}, {"kind": "driver"}, {"id": "d", "kind": "driver", "position": [1, 2]}):
        d = copy.deepcopy(good)
        d["cameras"] = [bad]
        assert list(v.iter_errors(d)), bad


# ---- Chrono: Driver Position <-> the driver camera -----------------------------------------------------------------
FIX = REPO / "svj-py" / "tests" / "fixtures" / "chrono_synth"


def test_chrono_driver_position_is_the_driver_camera_and_comes_back(tmp_path):
    d, rep = cc.chrono_to_svj(str(FIX / "synth" / "vehicle" / "Synth_Vehicle.json"), str(FIX), "synth/tire/Synth_FialaTire.json", origin="synthetic")
    c = d["cameras"][0]
    assert c["kind"] == "driver" and c["default"] is True and cam.check(d) == ([], [])
    assert c["orientation"] == [0, 0, 0, 1]                      # Chrono [1, 0, 0, 0] (w first) reordered
    shift = d["x_chrono"]["frame"]["shift_to_svj_origin"]
    kept = d["x_chrono"]["chassis"]["Driver Position"]["Location"]
    assert [a + b for a, b in zip(c["position"], shift)] == pytest.approx(kept, abs=1e-5)
    c["position"] = [c["position"][0] - 0.1, c["position"][1], c["position"][2] + 0.05]       # the user moves the eyes
    cc.finish_steering(d, rep)
    cc.svj_to_chrono(d, str(tmp_path), "rt", cc.Report("svj->chrono"))
    out = json.loads((tmp_path / "rt" / "chassis" / "rt_chassis.json").read_text())
    assert out["Driver Position"]["Location"] == pytest.approx([kept[0] - 0.1, kept[1], kept[2] + 0.05], abs=1e-5)


def test_a_rotated_driver_camera_is_written_to_chrono_with_w_first(tmp_path):
    d, rep = cc.chrono_to_svj(str(FIX / "synth" / "vehicle" / "Synth_Vehicle.json"), str(FIX), "synth/tire/Synth_FialaTire.json", origin="synthetic")
    s = math.sqrt(0.5)
    d["cameras"][0]["orientation"] = [0, 0, s, s]                  # SVJ [x, y, z, w]: 90 degrees about Z
    cc.finish_steering(d, rep)
    cc.svj_to_chrono(d, str(tmp_path), "rt", cc.Report("svj->chrono"))
    out = json.loads((tmp_path / "rt" / "chassis" / "rt_chassis.json").read_text())
    assert out["Driver Position"]["Orientation"] == pytest.approx([s, 0, 0, s], abs=1e-6)       # Chrono [w, x, y, z]
    assert cc._quat_wxyz_to_xyzw([s, 0, 0, s]) == [0, 0, s, s]
