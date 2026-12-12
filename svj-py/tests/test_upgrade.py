"""tools/upgrade.py: pre-v0.111 files to the current spec version."""
import copy
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools"))
import upgrade as up                      # noqa: E402
import reference_check as rc              # noqa: E402
import constraints_check as cc            # noqa: E402

EXAMPLE = REPO / "examples" / "skeleton_4wd_solid_axle.svj.json"


def old_file():
    """The example as it was written before v0.111: axes pointing right, no inertias."""
    d = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    d["_metadata"]["version"] = "0.109"
    for c in d["constraints"]:
        if c["id"].startswith("hinge_wheel"):
            for side in ("frame_a", "frame_b"):
                c[side]["orientation"] = [math.sqrt(0.5), 0.0, 0.0, math.sqrt(0.5)]
    for b in d["chassis"]["mass_bodies"]:
        b.pop("inertia", None)
        b.pop("x_inertia_estimated", None)
    return d


def test_upgrade_turns_the_hinges_and_fills_inertias():
    d = old_file()
    notes = up.upgrade(d)
    assert d["_metadata"]["version"] == up.current_version()
    assert any("point left" in n for n in notes) and any("estimated" in n for n in notes)
    for c in d["constraints"]:
        if c["id"].startswith("hinge_wheel"):
            assert cc.quat_to_mat(c["frame_a"]["orientation"])[1][2] > 0.99      # +Z points left (ISO +Y)
    bodies = [b for b in d["chassis"]["mass_bodies"] if b.get("mass", 0) > 0]
    for b in bodies:
        i = b["inertia"]
        a, b_, c_ = i["Ixx"], i["Iyy"], i["Izz"]
        assert min(a, b_, c_) > 0 and a + b_ >= c_ and b_ + c_ >= a and c_ + a >= b_
    errors, warnings = rc.check(d)
    assert errors == [] and not any("spin" in w or "points right" in w for w in warnings)


def test_upgrade_leaves_a_current_file_alone():
    d = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    before = copy.deepcopy(d)
    assert up.upgrade(d) == [] and d == before


def test_no_shipped_vehicle_is_older_than_v0_111():
    for f in sorted((REPO / "examples").rglob("*.svj.json")) + sorted((REPO / "templates").glob("*.svj.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        assert up.upgrade(d) == [], f.name
