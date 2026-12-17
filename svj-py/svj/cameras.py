"""
SVJ camera positions (spec section 31, v0.117)
==============================================
`cameras[]`: where the driver's eyes are and the alternative views of a vehicle. Each camera is fixed to a body
(`chassis` by default) and follows it when the body moves.

Usage:
    python tools/camera_check.py <file.svj.json> [file2 ...]
"""
import argparse
import json
import math
import sys

KINDS = ("driver", "interior", "hood", "bumper", "wheel", "chase", "exterior")
DRIVER_TO_WHEEL = 1.2        # m, the driver's eyes are within this distance of the steering wheel hub
FAR = 20.0                   # m, a fixed camera farther than this from the vehicle origin is almost surely a mistake
QUAT_ERROR = 1e-2


def _vec(v, n=3):
    return isinstance(v, list) and len(v) == n and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v)


def cameras(doc):
    return [c for c in (doc.get("cameras") or []) if isinstance(c, dict)]


def default_camera(doc):
    """The camera the viewer starts in: the one marked `default`, else the first `driver` camera, else None."""
    cams = cameras(doc)
    for c in cams:
        if c.get("default") is True:
            return c
    return next((c for c in cams if c.get("kind") == "driver"), None)


def check(doc):
    """(errors, warnings) of `cameras[]`."""
    errors, warnings = [], []
    if "cameras" not in doc:
        return errors, warnings
    if not isinstance(doc["cameras"], list):
        return ["cameras must be an array"], warnings
    ch = doc.get("chassis") if isinstance(doc.get("chassis"), dict) else {}
    bodies = {b.get("id") for b in (ch.get("mass_bodies") or []) if isinstance(b, dict)} | {"chassis"}
    wheel = ((doc.get("steering") or {}).get("steering_wheel") or {}).get("position") if isinstance(doc.get("steering"), dict) else None
    seen, defaults, drivers = set(), [], []
    for i, c in enumerate(doc["cameras"]):
        if not isinstance(c, dict):
            errors.append(f"cameras[{i}] must be an object")
            continue
        cid = c.get("id")
        w = f"camera '{cid}'" if isinstance(cid, str) else f"cameras[{i}]"
        if not isinstance(cid, str) or not cid:
            errors.append(f"{w}: id is required")
        elif cid in seen:
            errors.append(f"{w}: duplicate camera id")
        seen.add(cid)
        kind = c.get("kind")
        body = c.get("body", "chassis")
        if body not in bodies:
            errors.append(f"{w}: body '{body}' is not 'chassis' or a chassis.mass_bodies[].id")
        pos = c.get("position")
        if kind == "chase":
            ch_ = c.get("chase")
            if not isinstance(ch_, dict) or not isinstance(ch_.get("distance"), (int, float)) or ch_["distance"] <= 0:
                errors.append(f"{w}: a chase camera needs chase.distance > 0")
            if pos is not None:
                warnings.append(f"{w}: a chase camera follows the vehicle; its position is ignored")
        else:
            if pos is None:
                errors.append(f"{w}: position is required")
            elif not _vec(pos):
                errors.append(f"{w}: position must be three numbers")
            elif max(abs(x) for x in pos) > FAR:
                warnings.append(f"{w}: position {pos} is more than {FAR:g} m from the vehicle origin")
            if "chase" in c:
                warnings.append(f"{w}: chase parameters on a camera that is not kind 'chase'")
        q = c.get("orientation")
        if q is not None:
            if not _vec(q, 4):
                errors.append(f"{w}: orientation must be a quaternion [x, y, z, w]")
            elif abs(math.sqrt(sum(x * x for x in q)) - 1.0) > QUAT_ERROR:
                warnings.append(f"{w}: orientation is not a unit quaternion (norm {math.sqrt(sum(x * x for x in q)):.3f})")
        if c.get("default") is True:
            defaults.append(cid)
        if kind == "driver":
            drivers.append(cid)
            if _vec(pos) and _vec(wheel) and body == "chassis":
                d = math.dist(pos, wheel)
                if d > DRIVER_TO_WHEEL:
                    warnings.append(f"{w}: the driver's eyes are {d:.2f} m from the steering wheel hub (more than {DRIVER_TO_WHEEL:g} m)")
                elif pos[0] > wheel[0]:
                    warnings.append(f"{w}: the driver's eyes are ahead of the steering wheel hub (x {pos[0]:g} > {wheel[0]:g})")
    if len(defaults) > 1:
        errors.append(f"cameras: more than one camera is the default ({', '.join(map(str, defaults))})")
    if len(drivers) > 1:
        warnings.append(f"cameras: more than one driver camera ({', '.join(map(str, drivers))}); use kind 'interior' for the others")
    return errors, warnings


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check cameras[] of SVJ files")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args(argv)
    bad = 0
    for f in a.files:
        with open(f, encoding="utf-8") as fh:
            doc = json.load(fh)
        e, w = check(doc)
        cams = cameras(doc)
        print(f"{f}: {len(cams)} camera(s), {len(e)} error(s), {len(w)} warning(s)")
        for m in e:
            print("  ERROR", m)
        for m in w:
            print("  WARN ", m)
        bad += bool(e)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
