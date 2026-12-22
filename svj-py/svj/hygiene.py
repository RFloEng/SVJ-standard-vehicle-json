"""Mistakes a schema cannot or does not report: non-finite numbers, misspelt keys, non-SI units, reserved ids and
asset paths that leave the folder."""
from __future__ import annotations

import difflib
import json
import math
import re
from functools import lru_cache
from pathlib import Path

_CHECKED = ("", "_metadata", "chassis", "powertrain", "aerodynamics", "steering", "brakes", "driver_controls")


@lru_cache(maxsize=1)
def _known() -> dict:
    schema = json.loads((Path(__file__).resolve().parent / "svj.schema.json").read_text(encoding="utf-8"))
    out = {}
    for name in _CHECKED:
        node = schema if not name else schema.get("properties", {}).get(name, {})
        out[name] = sorted(node.get("properties", {}))
    return out


def _non_finite(node, path, found):
    if isinstance(node, float) and not math.isfinite(node):
        found.append(path or "<root>")
    elif isinstance(node, dict):
        for k, v in node.items():
            _non_finite(v, f"{path}.{k}" if path else str(k), found)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _non_finite(v, f"{path}[{i}]", found)


def check(doc):
    errors, warnings = [], []
    if not isinstance(doc, dict):
        return errors, warnings
    bad = []
    _non_finite(doc, "", bad)
    for path in bad[:10]:
        errors.append(f"{path}: NaN and Infinity are not numbers JSON allows")
    for name, known in _known().items():
        node = doc if not name else doc.get(name)
        for key in node if isinstance(node, dict) else []:
            if key in known or str(key).startswith(("x_", "_", "$")):
                continue
            close = difflib.get_close_matches(key, [k for k in known if k not in node], n=1, cutoff=0.85)
            if close:
                where = f"{name}.{key}" if name else key
                warnings.append(f"{where}: unknown key, did you mean '{close[0]}'?")
    meta = doc.get("_metadata")
    if isinstance(meta, dict) and meta.get("units") == "millimeters":
        warnings.append("_metadata.units is 'millimeters': it describes the meshes only, every value in the file is read as SI")
    chassis = doc.get("chassis")
    for body in (chassis.get("mass_bodies") or []) if isinstance(chassis, dict) else []:
        if isinstance(body, dict) and body.get("id") in ("chassis", "ground"):
            errors.append(f"chassis.mass_bodies: '{body['id']}' is a reserved body id")
    assets = doc.get("assets")
    for mesh in (assets.get("meshes") or []) if isinstance(assets, dict) else []:
        uri = mesh.get("uri") if isinstance(mesh, dict) else None
        if isinstance(uri, str) and (re.match(r"^([A-Za-z][A-Za-z0-9+.-]*:|[\\/])", uri) or ".." in re.split(r"[\\/]", uri)):
            errors.append(f"assets.meshes '{mesh.get('id')}': uri must be a relative path inside the file's folder (spec 22.2)")
    return errors, warnings
