#!/usr/bin/env python3
"""
SVJ controller scripts (spec §32) — Lua behaviour for driver aids and other controllers.

A top-level `controllers[]` entry names a controller (`kind`: abs, traction_control, stability_control, launch_control or
custom), the script that implements it (`script`: `language` "lua", and `uri` to a file beside the SVJ file, with its
`sha256`, or `source` in the file), the fixed call `rate`, the signals it reads (`inputs`) and writes (`outputs`) from the
catalogue of §32.3, a `fallback` path to the declarative aid a reader without a Lua runtime uses, and `script.conformance[]`
steps (inputs and the outputs the script must give) so that any interpreter can be checked against the same numbers.

The script defines `step(inputs, dt, state)` and returns a table of outputs. `state` is a table that persists between calls
(empty at the start). Scalars are numbers; per-station signals are tables keyed by the station id.

Checks (check(doc, base_dir)):
  * errors: structure and ids, language, exactly one of `uri` / `source`, a `uri` that is relative and stays inside the
    folder, the file's `sha256`, a rate above zero, signal names outside the catalogue, a `fallback` path that does not
    resolve, a forbidden library in the source (io, os, require, load, dofile, loadfile, debug, package), a script that
    does not compile, a conformance step that the script does not reproduce;
  * warnings: a missing file when no base directory is given, `math.random` (not deterministic), no `fallback`,
    a catalogue signal declared but never mentioned in the source, and no Lua runtime (lupa) to compile and run it.

A tyre set may carry a `script` instead of (or beside) `pacejka` (spec 32.7): `forces(inputs, dt, state)` with Fz, kappa,
alpha, gamma, pressure, Vx and mu in and Fx, Fy, Mz and My out; it is checked like a controller script.

A Lua runtime is optional: with the `lupa` package the script is compiled and the conformance steps are run in the sandbox
of spec §32.4; without it the structural checks still run.

Usage:  python tools/script_check.py file.svj.json
Library: check(doc, base_dir=None) -> (errors, warnings);  run_step(source, inputs, dt, state=None, entry="step") -> outputs
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

KINDS = ("abs", "traction_control", "stability_control", "launch_control", "custom")
LANGUAGES = ("lua",)

# Signal catalogue (spec 32.3): name -> "scalar" or "station" (a table keyed by the id of a wheel station).
INPUTS = {
    "time": "scalar", "speed": "scalar", "yaw_rate": "scalar", "lateral_acceleration": "scalar",
    "longitudinal_acceleration": "scalar", "steering_angle": "scalar", "throttle": "scalar", "brake_pedal": "scalar",
    "clutch": "scalar", "gear": "scalar", "engine_rpm": "scalar", "engine_torque": "scalar", "level": "scalar",
    "wheel_speed": "station", "wheel_slip_ratio": "station", "wheel_slip_angle": "station", "wheel_load": "station",
    "brake_pressure": "station",
}
# Tyre scripts (spec 32.7): the inputs and outputs of `forces(inputs, dt, state)`, in the tyre axes of 11.13.
TYRE_INPUTS = ("Fz", "kappa", "alpha", "gamma", "pressure", "Vx", "mu")
TYRE_OUTPUTS = ("Fx", "Fy", "Mz", "My")
OUTPUTS = {
    "throttle_limit": "scalar", "engine_torque_cut": "scalar", "clutch_request": "scalar", "rev_limit": "scalar",
    "brake_release": "station", "brake_apply": "station",
}
FORBIDDEN = ("io", "os", "require", "load", "loadstring", "dofile", "loadfile", "debug", "package", "collectgarbage")
MAX_SOURCE = 256 * 1024            # bytes of source a reader must accept
INSTRUCTION_BUDGET = 2_000_000     # VM instructions per call in the reference sandbox
MAX_MEMORY = 64 * 1024 * 1024      # bytes a script may allocate in the reference sandbox
_ID = re.compile(r"\S+")


# ── source helpers ────────────────────────────────────────────────────────────
def _source_text(script):
    src = script.get("source")
    if isinstance(src, list):
        return "\n".join(str(x) for x in src)
    return src if isinstance(src, str) else None


def _strip(src):
    """The source without comments and string contents, so that a search for a library name finds code only."""
    src = re.sub(r"--\[(=*)\[.*?\]\1\]", " ", src, flags=re.S)
    src = re.sub(r"--[^\n]*", " ", src)
    src = re.sub(r"\[(=*)\[.*?\]\1\]", '""', src, flags=re.S)
    src = re.sub(r'"(?:\\.|[^"\\\n])*"', '""', src)
    return re.sub(r"'(?:\\.|[^'\\\n])*'", '""', src)


def forbidden_in(src):
    code = _strip(src)
    return sorted(w for w in FORBIDDEN if re.search(r"(?<![\w.])" + w + r"(?![\w])", code))


def _safe_uri(uri):
    if not isinstance(uri, str) or not uri:
        return "uri must be a non-empty string"
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", uri) or uri.startswith(("/", "\\")):
        return f"uri '{uri}' must be a relative path, not absolute or a URL"
    if ".." in Path(uri.replace("\\", "/")).parts:
        return f"uri '{uri}' must stay inside the folder of the SVJ file (no '..')"
    return None


def load_source(script, base_dir):
    """(text, error). The source of a script: inline, or read from `uri` under base_dir."""
    text = _source_text(script)
    if text is not None:
        return text, None
    uri = script.get("uri")
    if uri is None or base_dir is None:
        return None, None
    bad = _safe_uri(uri)
    if bad:
        return None, bad
    path = Path(base_dir) / uri.replace("\\", "/")
    if not path.is_file():
        return None, f"script file '{uri}' not found beside the SVJ file"
    try:
        path.resolve().relative_to(Path(base_dir).resolve())
    except ValueError:
        return None, f"uri '{uri}' leads outside the folder of the SVJ file (a link?)"
    return path.read_bytes().decode("utf-8", "replace"), None


# ── Lua runtime (optional) ────────────────────────────────────────────────────
def _lupa():
    try:
        import lupa
        return lupa
    except Exception:
        return None


_SANDBOX = """
local sethook = debug.sethook
local budget = ...
local env = {
  assert = assert, error = error, ipairs = ipairs, next = next, pairs = pairs, pcall = pcall, select = select,
  tonumber = tonumber, tostring = tostring, type = type, unpack = table.unpack,
  string = {byte = string.byte, char = string.char, find = string.find, format = string.format, gmatch = string.gmatch,
            gsub = string.gsub, len = string.len, lower = string.lower, match = string.match, rep = string.rep,
            sub = string.sub, upper = string.upper},
  table = {concat = table.concat, insert = table.insert, remove = table.remove, sort = table.sort, unpack = table.unpack},
  math = {abs = math.abs, acos = math.acos, asin = math.asin, atan = math.atan, ceil = math.ceil, cos = math.cos,
          exp = math.exp, floor = math.floor, fmod = math.fmod, huge = math.huge, log = math.log, max = math.max,
          min = math.min, pi = math.pi, sin = math.sin, sqrt = math.sqrt, tan = math.tan, tointeger = math.tointeger,
          type = math.type},
}
env._G = env
return function(source, entry, inputs, dt, state)
  local chunk, err = load(source, "script", "t", env)
  if not chunk then error(err, 0) end
  local trip
  trip = function()
    sethook(trip, "", 1)           -- from now on every instruction raises: a script cannot catch the error and carry on
    error("instruction budget exceeded", 0)
  end
  sethook(trip, "", budget)
  local ok, e = pcall(chunk)
  if not ok then sethook(); error(e, 0) end
  local fn = env[entry]
  if type(fn) ~= "function" then sethook(); error("the script defines no function '" .. entry .. "'", 0) end
  local ok2, out = pcall(fn, inputs, dt, state)
  sethook()
  if not ok2 then error(out, 0) end
  return out
end
"""


def _to_lua(lua, v):
    if isinstance(v, dict):
        return lua.table_from({k: _to_lua(lua, x) for k, x in v.items()})
    if isinstance(v, list):
        return lua.table_from([_to_lua(lua, x) for x in v])
    return v


def _from_lua(lupa, v):
    if lupa.lua_type(v) == "table":
        return {k: _from_lua(lupa, x) for k, x in v.items()}
    return v


def run_step(source, inputs, dt, state=None, entry="step", budget=INSTRUCTION_BUDGET):
    """Run one call of a script in the sandbox of spec 32.4. Needs `lupa`. Returns (outputs dict, state dict)."""
    lupa = _lupa()
    if lupa is None:
        raise RuntimeError("no Lua runtime: pip install lupa")
    lua = lupa.LuaRuntime(register_eval=False, unpack_returned_tuples=True, max_memory=MAX_MEMORY)
    run = lua.execute(_SANDBOX, budget)
    st = _to_lua(lua, state or {})
    out = run(source, entry, _to_lua(lua, inputs), dt, st)
    return _from_lua(lupa, out) or {}, _from_lua(lupa, st)


def tyre_forces(tire_set, base_dir, inputs, dt=0.001, state=None):
    """Evaluate the `script` of a tyre set (spec 32.7): inputs Fz, kappa, alpha, gamma, pressure, Vx, mu -> (outputs, state).
    A set without a script raises ValueError; the Magic Formula of a set with `pacejka` is `svj.tiremodel.forces`."""
    sc = tire_set.get("script")
    if not isinstance(sc, dict):
        raise ValueError("the tyre set has no `script` block")
    text, err = load_source(sc, base_dir)
    if text is None:
        raise ValueError(err or "the script has no readable source")
    full = {"mu": 1.0, "gamma": 0.0, **inputs}
    return run_step(text, full, dt, state, sc.get("entry", "forces"))


def compile_error(source):
    """None when the source loads in the sandbox (syntax only), else the message. None too without a runtime."""
    lupa = _lupa()
    if lupa is None:
        return None
    lua = lupa.LuaRuntime(register_eval=False)
    ok, err = lua.eval("function(s) local f, e = load(s, 'script', 't', {}) return f ~= nil, e end")(source)
    return None if ok else str(err)


# ── checks ────────────────────────────────────────────────────────────────────
def _close(a, b, tol):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= tol * max(1.0, abs(b))
    return a == b


_NO_NEUTRAL = ("clutch_request", "rev_limit")       # not returning them means no request, which no number states


def _compare(want, got, tol, path=""):
    if isinstance(want, dict):
        if not isinstance(got, dict):
            return [f"{path or 'outputs'}: expected a table, the script gave {got!r}"]
        out = []
        for k, v in want.items():
            if k not in got:                                  # what the script does not return is neutral (spec 32.3)
                neutral = None if not path and k in _NO_NEUTRAL else 1 if not path and k == "throttle_limit" else 0
                if isinstance(v, dict) or neutral is None:
                    out += [f"{path}{k}: missing from the script's outputs"]
                else:
                    out += _compare(v, neutral, tol, f"{path}{k}.")
            else:
                out += _compare(v, got[k], tol, f"{path}{k}.")
        return out
    return [] if _close(got, want, tol) else [f"{path.rstrip('.')}: expected {want!r}, the script gave {got!r}"]


def _check_signals(where, names, catalogue, kind, errors):
    if not isinstance(names, list) or not names:
        errors.append(f"{where}: {kind} must be a non-empty list of signal names")
        return []
    ok = []
    for n in names:
        if isinstance(n, str) and (n in catalogue or n.startswith("x_")):
            ok.append(n)
        else:
            errors.append(f"{where}: unknown {kind[:-1]} signal {n!r} (spec 32.3)")
    return ok


def _check_script(where, script, base_dir, dt_default, ins, outs, default_entry, errors, warnings, declared=()):
    """Checks shared by controllers and tyre models: the language, the source (inline or file and hash), the sandbox rules,
    compilation and the conformance steps. `ins` / `outs` are the signal names a step may use; `declared` the ones to look
    for in the source."""
    if not isinstance(script, dict):
        errors.append(f"{where} must be an object")
        return
    if script.get("language") not in LANGUAGES:
        errors.append(f"{where}.language {script.get('language')!r} is not supported (one of {', '.join(LANGUAGES)})")
    has_uri, has_src = "uri" in script, "source" in script
    if has_uri == has_src:
        errors.append(f"{where} needs exactly one of 'uri' and 'source'")
        return
    entry = script.get("entry", default_entry)
    text, err = load_source(script, base_dir)
    if has_uri and _safe_uri(script["uri"]):
        errors.append(f"{where}: {_safe_uri(script['uri'])}")
    elif err:
        errors.append(f"{where}: {err}")
    elif has_uri and text is None:
        warnings.append(f"{where}: file '{script['uri']}' not read (no base directory)")
    if has_uri and text is not None and isinstance(script.get("sha256"), str):
        digest = hashlib.sha256((Path(base_dir) / script["uri"].replace("\\", "/")).read_bytes()).hexdigest()
        if digest != script["sha256"].lower():
            errors.append(f"{where}.sha256 does not match the file (it is {digest})")
    if has_uri and "sha256" not in script:
        warnings.append(f"{where}: no sha256 for the file; add it so that a change is noticed")

    runnable = False
    if text is not None:
        if len(text.encode("utf-8")) > MAX_SOURCE:
            errors.append(f"{where}: source is larger than {MAX_SOURCE} bytes")
        bad = forbidden_in(text)
        if bad:
            errors.append(f"{where} uses forbidden libraries or functions: {', '.join(bad)} (spec 32.4)")
        code = _strip(text)
        if re.search(r"math\.random", code):
            warnings.append(f"{where} uses math.random, which is not deterministic; it is not available in the sandbox")
        for n in declared:
            if not re.search(r"\b" + re.escape(n) + r"\b", code):
                warnings.append(f"{where}: signal '{n}' is declared but the source never mentions it")
        if not bad:
            ce = compile_error(text)
            if ce:
                errors.append(f"{where} does not compile: {ce}")
            elif _lupa() is None:
                warnings.append(f"{where}: no Lua runtime (pip install lupa); the script was not compiled or run")
            else:
                runnable = True

    conf = script.get("conformance")
    if conf is not None and not isinstance(conf, list):
        errors.append(f"{where}.conformance must be an array")
        conf = None
    for j, step in enumerate(conf or []):
        sw = f"{where}.conformance[{j}]"
        if not isinstance(step, dict) or not isinstance(step.get("inputs"), dict) or not isinstance(step.get("outputs"), dict):
            errors.append(f"{sw}: needs 'inputs' and 'outputs' objects")
            continue
        for k in step["inputs"]:
            if k not in ins:
                errors.append(f"{sw}.inputs: '{k}' is not one of the inputs of this script")
        for k in step["outputs"]:
            if k not in outs:
                errors.append(f"{sw}.outputs: '{k}' is not one of the outputs of this script")
        if not runnable:
            continue
        try:
            got, _ = run_step(text, step["inputs"], step.get("dt", dt_default), step.get("state"), entry)
        except Exception as e:
            errors.append(f"{sw}: the script failed ({str(e).splitlines()[0] if str(e) else type(e).__name__})")
            continue
        for m in _compare(step["outputs"], got, float(step.get("tolerance", 1e-6))):
            errors.append(f"{sw}: {m}")


def check_controller(doc, c, i, base_dir, errors, warnings):
    cid = c.get("id") if isinstance(c.get("id"), str) else f"#{i}"
    where = f"controllers[{cid}]"
    if c.get("kind") not in KINDS:
        errors.append(f"{where}.kind {c.get('kind')!r} is not one of {', '.join(KINDS)}")
    rate = c.get("rate")
    good_rate = isinstance(rate, (int, float)) and not isinstance(rate, bool) and rate > 0
    if not good_rate:
        errors.append(f"{where}.rate must be a number above zero (Hz)")
    ins = _check_signals(where, c.get("inputs"), INPUTS, "inputs", errors)
    outs = _check_signals(where, c.get("outputs"), OUTPUTS, "outputs", errors)
    _check_script(f"{where}.script", c.get("script"), base_dir, 1.0 / rate if good_rate else 0.01, ins, outs, "step",
                  errors, warnings, [n for n in ins + outs if n in INPUTS | OUTPUTS])
    fb = c.get("fallback")
    if fb is None:
        warnings.append(f"{where}: no fallback; a reader without a Lua runtime has nothing to use")
    else:
        try:
            from svj import setups
            setups.get_path(doc, fb)
        except Exception:
            errors.append(f"{where}.fallback '{fb}' does not resolve in the file")


def check_tyres(doc, base_dir, errors, warnings):
    sets = (doc.get("tires") or {}).get("sets") if isinstance(doc.get("tires"), dict) else None
    for sid, ts in (sets.items() if isinstance(sets, dict) else []):
        if not isinstance(ts, dict) or "script" not in ts:
            continue
        where = f"tires.sets.{sid}.script"
        _check_script(where, ts["script"], base_dir, 0.001, list(TYRE_INPUTS), list(TYRE_OUTPUTS), "forces", errors, warnings)
        if "pacejka" not in ts:
            warnings.append(f"tires.sets.{sid}: a script and no pacejka; a reader without a Lua runtime has no tyre model "
                            "(give a Magic Formula approximation, spec 32.7)")
        sc = ts["script"].get("conformance") if isinstance(ts["script"], dict) else None
        if not sc:
            warnings.append(f"{where}: no conformance steps; give some so that another interpreter can be checked")


def check(doc, base_dir=None):
    errors, warnings = [], []
    if not isinstance(doc, dict):
        return errors, warnings
    check_tyres(doc, base_dir, errors, warnings)
    ctrls = doc.get("controllers")
    if ctrls is None:
        return errors, warnings
    if not isinstance(ctrls, list):
        return ["controllers must be an array"], warnings
    seen = set()
    for i, c in enumerate(ctrls):
        if not isinstance(c, dict):
            errors.append(f"controllers[{i}] must be an object")
            continue
        cid = c.get("id")
        if not isinstance(cid, str) or not _ID.fullmatch(cid):
            errors.append(f"controllers[{i}].id is missing or not a string")
        elif cid in seen:
            errors.append(f"controllers[{i}].id '{cid}' is used twice")
        else:
            seen.add(cid)
        check_controller(doc, c, i, base_dir, errors, warnings)
    return errors, warnings


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    path = Path(argv[1])
    doc = json.loads(path.read_text(encoding="utf-8"))
    errors, warnings = check(doc, path.parent)
    for w in warnings:
        print("  WARN  ", w)
    for e in errors:
        print("  ERROR ", e)
    n = len(doc.get("controllers") or [])
    if not errors and not warnings:
        print(f"  OK     {n} controller(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
