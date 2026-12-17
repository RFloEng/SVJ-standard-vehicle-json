"""Lua controllers (v0.119, spec 32): structure, files and hashes, sandbox, conformance."""

import copy
import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

from svj import scripts as sc   # noqa: E402

HAS_LUA = sc._lupa() is not None
needs_lua = pytest.mark.skipif(not HAS_LUA, reason="lupa is not installed")

EXAMPLE = REPO_ROOT / "examples" / "controller_traction_control.svj.json"
SRC = ["function step(inputs, dt, state)", "  return { engine_torque_cut = inputs.speed > 1 and 0.5 or 0 }", "end"]


def controller(conformance=None, **kw):
    c = {"id": "c", "kind": "traction_control", "rate": 100, "inputs": ["speed"], "outputs": ["engine_torque_cut"],
         "script": {"language": "lua", "source": list(SRC)}, "fallback": "driver_controls.traction_control"}
    c.update(kw)
    if conformance is not None:
        c["script"] = {**c["script"], "conformance": conformance}
    return c


def doc(c=None):
    return {"driver_controls": {"traction_control": {"enabled": True}}, "controllers": [c or controller()]}


def errs(d, base=None):
    return sc.check(d, base)[0]


def test_example_is_clean():
    d = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    e, w = sc.check(d, EXAMPLE.parent)
    assert e == []
    assert not [x for x in w if "runtime" not in x]


def test_valid_inline_controller():
    e, w = sc.check(doc())
    assert e == [] and not [x for x in w if "runtime" not in x]


@pytest.mark.parametrize("change,needle", [
    ({"kind": "esp"}, "kind"),
    ({"rate": 0}, "rate"),
    ({"inputs": ["speed", "gps"]}, "unknown input signal 'gps'"),
    ({"outputs": ["warp"]}, "unknown output signal"),
    ({"fallback": "driver_controls.nothing"}, "fallback"),
    ({"script": {"language": "python", "source": "x"}}, "language"),
    ({"script": {"language": "lua"}}, "exactly one"),
    ({"script": {"language": "lua", "uri": "a.lua", "source": "x"}}, "exactly one"),
])
def test_structure_errors(change, needle):
    assert any(needle in e for e in errs(doc(controller(**change))))


def test_duplicate_ids():
    d = doc()
    d["controllers"].append(controller())
    assert any("used twice" in e for e in errs(d))


@pytest.mark.parametrize("uri", ["../x.lua", "/etc/x.lua", "C:/x.lua", "https://example.com/x.lua", "a/../../x.lua"])
def test_uri_must_stay_inside(uri):
    c = controller(script={"language": "lua", "uri": uri})
    assert any("uri" in e for e in errs(doc(c), Path(".")))


def test_file_hash_and_missing_file(tmp_path):
    (tmp_path / "s.lua").write_text("\n".join(SRC), encoding="utf-8")
    h = hashlib.sha256((tmp_path / "s.lua").read_bytes()).hexdigest()
    ok = controller(script={"language": "lua", "uri": "s.lua", "sha256": h})
    assert errs(doc(ok), tmp_path) == []
    bad = controller(script={"language": "lua", "uri": "s.lua", "sha256": "0" * 64})
    assert any("sha256" in e for e in errs(doc(bad), tmp_path))
    gone = controller(script={"language": "lua", "uri": "nope.lua"})
    assert any("not found" in e for e in errs(doc(gone), tmp_path))
    _, w = sc.check(doc(controller(script={"language": "lua", "uri": "s.lua"})), tmp_path)
    assert any("sha256" in x for x in w)


@pytest.mark.parametrize("code", ["os.execute('x')", "io.open('f')", "require('x')", "load('x')", "debug.getinfo(1)", "dofile('x')"])
def test_forbidden_libraries(code):
    src = ["function step(i, dt, s)", "  " + code, "  return {}", "end"]
    assert any("forbidden" in e for e in errs(doc(controller(script={"language": "lua", "source": src}))))


def test_forbidden_names_in_comments_and_strings_are_fine():
    src = ["-- never call os.execute here", "function step(i, dt, s)", "  local t = 'io.open'", "  return {engine_torque_cut = #t * 0}", "end"]
    assert not any("forbidden" in e for e in errs(doc(controller(script={"language": "lua", "source": src}))))


@needs_lua
def test_syntax_error_is_reported():
    c = controller(script={"language": "lua", "source": "function step( end"})
    assert any("does not compile" in e for e in errs(doc(c)))


@needs_lua
def test_conformance_pass_and_fail():
    good = controller(conformance=[{"inputs": {"speed": 5}, "outputs": {"engine_torque_cut": 0.5}},
                                   {"inputs": {"speed": 0}, "outputs": {"engine_torque_cut": 0}}])
    assert errs(doc(good)) == []
    bad = controller(conformance=[{"inputs": {"speed": 5}, "outputs": {"engine_torque_cut": 0.9}}])
    assert any("expected 0.9" in e for e in errs(doc(bad)))
    stray = controller(conformance=[{"inputs": {"gear": 2}, "outputs": {"engine_torque_cut": 0}}])
    assert any("not one of the inputs of this script" in e for e in errs(doc(stray)))


@needs_lua
def test_sandbox_blocks_libraries_and_runaway_loops():
    with pytest.raises(Exception, match="io"):
        sc.run_step("function step() return io.open('x') end", {}, 0.01)
    with pytest.raises(Exception, match="budget"):
        sc.run_step("function step() while true do end end", {}, 0.01)
    with pytest.raises(Exception, match="random"):
        sc.run_step("function step() return {a = math.random()} end", {}, 0.01)


@needs_lua
def test_pcall_cannot_swallow_the_budget():
    src = "function step() while true do pcall(function() while true do end end) end end"
    with pytest.raises(Exception, match="budget"):
        sc.run_step(src, {}, 0.01, budget=100_000)


@needs_lua
def test_memory_is_bounded():
    with pytest.raises(MemoryError):
        sc.run_step("function step() local x = string.rep('x', 2^31) return {} end", {}, 0.01)


@needs_lua
def test_omitted_output_counts_as_zero():
    src = "function step() return {} end"
    c = controller(script={"language": "lua", "source": src}, conformance=[{"inputs": {"speed": 1}, "outputs": {"engine_torque_cut": 0}}])
    assert errs(doc(c)) == []
    c = controller(script={"language": "lua", "source": src}, conformance=[{"inputs": {"speed": 1}, "outputs": {"engine_torque_cut": 0.3}}])
    assert any("expected 0.3" in e for e in errs(doc(c)))


def test_symlink_out_of_the_folder_is_refused(tmp_path):
    outside = tmp_path / "outside.lua"
    outside.write_text("\n".join(SRC), encoding="utf-8")
    inner = tmp_path / "inner"
    inner.mkdir()
    try:
        (inner / "s.lua").symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("cannot create symlinks here")
    c = controller(script={"language": "lua", "uri": "s.lua"})
    assert any("outside the folder" in e for e in errs(doc(c), inner))


@needs_lua
def test_state_persists_between_calls():
    src = "function step(i, dt, s) s.n = (s.n or 0) + 1 return {engine_torque_cut = s.n} end"
    out, st = sc.run_step(src, {}, 0.01)
    out2, st2 = sc.run_step(src, {}, 0.01, st)
    assert out["engine_torque_cut"] == 1 and out2["engine_torque_cut"] == 2 and st2["n"] == 2


@needs_lua
def test_example_script_behaves():
    src = (EXAMPLE.parent / "scripts" / "traction_control.lua").read_text(encoding="utf-8")
    low, _ = sc.run_step(src, {"speed": 20, "wheel_slip_ratio": {"RL": 0.05}}, 0.05)
    high, _ = sc.run_step(src, {"speed": 20, "wheel_slip_ratio": {"RL": 0.5}}, 0.05)
    assert low["engine_torque_cut"] == 0 and high["engine_torque_cut"] == pytest.approx(0.8)


def test_schema_accepts_the_example_and_rejects_a_bad_controller():
    import jsonschema
    schema = json.loads((REPO_ROOT / "schema" / "svj.schema.json").read_text(encoding="utf-8"))
    d = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    assert not list(jsonschema.Draft7Validator(schema).iter_errors(d))
    bad = copy.deepcopy(d)
    bad["controllers"][0]["script"]["language"] = "python"
    bad["controllers"][0]["script"]["sha256"] = "xyz"
    assert list(jsonschema.Draft7Validator(schema).iter_errors(bad))


TYRE = REPO_ROOT / "examples" / "tire_script_example.svj.json"


def test_tyre_example_is_clean():
    d = json.loads(TYRE.read_text(encoding="utf-8"))
    e, w = sc.check(d, TYRE.parent)
    assert e == []
    assert not [x for x in w if "runtime" not in x]


def tyre_doc(**script):
    d = json.loads(TYRE.read_text(encoding="utf-8"))
    ts = d["tires"]["sets"]["scripted_245_40r18"]
    ts["script"].update(script)
    return d, ts


def test_tyre_script_without_pacejka_warns():
    d, ts = tyre_doc()
    del ts["pacejka"]
    _, w = sc.check(d, TYRE.parent)
    assert any("no pacejka" in x for x in w)


def test_tyre_script_without_conformance_warns():
    d, ts = tyre_doc()
    del ts["script"]["conformance"]
    _, w = sc.check(d, TYRE.parent)
    assert any("no conformance" in x for x in w)


def test_tyre_conformance_signal_names():
    d, ts = tyre_doc()
    ts["script"]["conformance"][0]["inputs"]["wheel_speed"] = 1
    ts["script"]["conformance"][0]["outputs"]["Mx"] = 0
    e, _ = sc.check(d, TYRE.parent)
    assert any("'wheel_speed'" in x for x in e) and any("'Mx'" in x for x in e)


@needs_lua
def test_tyre_script_evaluates_and_keeps_state():
    d = json.loads(TYRE.read_text(encoding="utf-8"))
    ts = d["tires"]["sets"]["scripted_245_40r18"]
    base = {"Fz": 4000, "kappa": 0.0, "alpha": 0.05, "pressure": 220000, "Vx": 20}
    out, st = sc.tyre_forces(ts, TYRE.parent, base, 0.01)
    assert out["Fy"] > 0 and out["Mz"] < 0 and out["Fx"] == pytest.approx(0)       # ISO axes: positive slip angle, positive Fy
    big, st = sc.tyre_forces(ts, TYRE.parent, {**base, "alpha": 0.1}, 0.01, st)
    assert out["Fy"] < big["Fy"] < out["Fy"] * 2                                     # the lag: not yet at the new steady value
    assert sc.tyre_forces(ts, TYRE.parent, {**base, "Fz": 0}, 0.01)[0] == {"Fx": 0, "Fy": 0, "Mz": 0, "My": 0}


@needs_lua
def test_tyre_script_agrees_roughly_with_its_pacejka_fallback():
    from svj.tiremodel import forces, params
    d = json.loads(TYRE.read_text(encoding="utf-8"))
    ts = d["tires"]["sets"]["scripted_245_40r18"]
    out, _ = sc.tyre_forces(ts, TYRE.parent, {"Fz": 4000, "kappa": 0.0, "alpha": 0.1, "pressure": 220000, "Vx": 20}, 0.01)
    mf = forces(params(ts), 4000, 0.0, 0.1, 0.0, 220000, 20)
    assert 0.5 < out["Fy"] / mf["Fy"] < 1.5                                           # an approximation, not the same curve


def test_tyre_schema():
    import jsonschema
    schema = json.loads((REPO_ROOT / "schema" / "svj.schema.json").read_text(encoding="utf-8"))
    d = json.loads(TYRE.read_text(encoding="utf-8"))
    assert not list(jsonschema.Draft7Validator(schema).iter_errors(d))
    d["tires"]["sets"]["scripted_245_40r18"]["script"]["language"] = "python"
    assert list(jsonschema.Draft7Validator(schema).iter_errors(d))
