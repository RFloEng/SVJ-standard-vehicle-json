"""
SVJ upgrade: bring a file written before v0.111 up to the current spec version.

Usage:
    python tools/upgrade.py <file.svj.json> [<file> ...] [--write]

Without --write nothing is changed; the planned changes are listed.

What it changes, only in files older than v0.111:
  - wheel hinges whose +Z axis points right are turned to point left (spec 24.4),
    by rotating both joint frames 180 degrees about their X axis;
  - every body with mass and no inertia gets an ESTIMATED one, marked
    "x_inertia_estimated": true (spec 7.4). The estimate is crude (wheel from the
    rim size, axle as a rod of one track width, anything else as a small ball):
    replace it with real data when there is any;
  - _metadata.version becomes the current spec version.

What it cannot decide is listed as "check:" notes and left alone.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import constraints_check as cc  # noqa: E402
import loop_solver as ls  # noqa: E402
from convert_frame import frame_of, ISO  # noqa: E402
from reference_check import DEFAULT_INERTIA_RADIUS  # noqa: E402

SCHEMA = Path(__file__).resolve().parent.parent / "schema" / "svj.schema.json"
TYRE_WALL = 0.11          # m added to the rim radius for the rolling tyre, when only the rim is known


def current_version():
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    return schema["properties"]["_metadata"]["properties"]["version"]["examples"][-1]


def _version(doc):
    try:
        return tuple(int(x) for x in str(doc["_metadata"]["version"]).split("."))
    except (KeyError, TypeError, ValueError):
        return (0,)


def _turn_wheel_hinges(doc, notes):
    left = 1.0 if frame_of(doc) == ISO else -1.0
    text = json.dumps(doc)
    for sid, st in ls._station_map(doc).items():
        h = ls._wheel_hinge(doc, st)
        if not h or h.get("joint_type") != "revolute":
            continue
        fr = cc._frame(doc, h, "a" if h.get("body_a") == st.get("upright_body") else "b")
        if fr is None:
            continue
        zy = cc.quat_to_mat(fr[1])[1][2]
        if not (abs(zy) > 0.5 and zy * left < 0):
            continue
        frames = [h.get("frame_a"), h.get("frame_b")]
        if not all(isinstance(f, dict) and isinstance(f.get("orientation"), list) for f in frames):
            notes.append(f"check: joint '{h.get('id')}' points right but is not written as two frames with an orientation; turn it by hand")
            continue
        for f in frames:
            x, y, z, w = f["orientation"]
            f["orientation"] = [w, z, -y, -x]          # q * (180 degrees about the frame's own X)
        notes.append(f"joint '{h.get('id')}': spin axis turned to point left")
        if text.count(json.dumps(h.get("id"))) > 1:
            notes.append(f"check: '{h.get('id')}' is referenced elsewhere; its coordinate changed sign")


def _diag(ixx, iyy, izz):
    return {"Ixx": round(ixx, 6), "Iyy": round(iyy, 6), "Izz": round(izz, 6), "Ixy": 0.0, "Ixz": 0.0, "Iyz": 0.0}


def _estimate_inertia(doc, body):
    """(inertia, how) for a mass body that has none."""
    m, bid = float(body["mass"]), str(body.get("id", ""))
    for st in doc.get("wheel_stations") or []:
        if st.get("wheel_body") == bid:
            wheel = st.get("wheel") or {}
            r = wheel.get("rim_diameter", 0.4) / 2.0 + TYRE_WALL
            width = wheel.get("rim_width", 0.2)
            spin = m * (0.7 * r) ** 2
            other = spin / 2.0 + m * width ** 2 / 12.0
            return _diag(other, spin, other), "wheel from the rim size"
    if any(k in bid for k in ("axle", "beam", "housing")):
        ch = doc.get("chassis") or {}
        length = ch.get("track_rear") or ch.get("track_front") or 1.6
        rod = m * length ** 2 / 12.0
        return _diag(rod, m * 0.15 ** 2, rod), "rod of one track width"
    ball = m * DEFAULT_INERTIA_RADIUS ** 2 if m < 2.0 else m * 0.1 ** 2
    return _diag(ball, ball, ball), "small ball"


def _fill_inertias(doc, notes):
    filled = {}
    for b in (doc.get("chassis") or {}).get("mass_bodies") or []:
        if not isinstance(b, dict) or not isinstance(b.get("mass"), (int, float)) or b["mass"] <= 0:
            continue
        if cc.body_inertia(b) is not None:
            continue
        if "inertia" in b:
            notes.append(f"check: mass_body '{b.get('id')}' has an inertia that cannot be read; left as it is")
            continue
        b["inertia"], how = _estimate_inertia(doc, b)
        b["x_inertia_estimated"] = True
        filled[how] = filled.get(how, 0) + 1
    for how, n in filled.items():
        notes.append(f"{n} inertia(s) estimated ({how})")


def upgrade(doc, target=None):
    """Upgrade `doc` in place. Returns the notes; an empty list means nothing to do."""
    notes = []
    if _version(doc) >= (0, 111):
        return notes
    target = target or current_version()
    _turn_wheel_hinges(doc, notes)
    _fill_inertias(doc, notes)
    old = doc["_metadata"].get("version")
    doc["_metadata"]["version"] = target
    notes.append(f"version {old} -> {target}")
    return notes


def main(argv):
    files = [a for a in argv if not a.startswith("--")]
    if not files or "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    write = "--write" in argv
    for name in files:
        path = Path(name)
        doc = json.loads(path.read_text(encoding="utf-8"))
        notes = upgrade(doc)
        print(f"{path}: {'nothing to do' if not notes else ''}")
        for n in notes:
            print(f"  {n}")
        if notes and write:
            path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    if not write:
        print("(dry run: add --write to change the files)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
