"""
SVJ Schema Validator
====================
Validates one or more SVJ files against the canonical JSON Schema.

Usage:
    python tools/validate.py <file.svj.json> [file2 ...] [--schema path/to/schema] [--strict]

Options:
    --schema PATH   Override the schema file path (default: schema/svj.schema.json)
    --strict        Exit non-zero even on warnings (currently: version < 0.99, multi-axle warnings)
    -h, --help      Show this help text and exit.

In addition to the JSON Schema, runs the multi-axle cross-reference rules in
tools/multiaxle_check.py (spec §23.7) and the differential-control rules in
tools/drivetrain_check.py (spec §10.6.1, §10.8.1) and the multibody
cross-references in tools/multibody_check.py (body_ref, parent, orientation, outboard_ref).
"""

import copy
import json
import sys
import warnings as _warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from multiaxle_check import check as multiaxle_check  # noqa: E402
from drivetrain_check import check as drivetrain_check  # noqa: E402
from multibody_check import check as multibody_check  # noqa: E402
from constraints_check import check as constraints_check  # noqa: E402
from engine_check import check as engine_check  # noqa: E402
from powertrain_check import check as powertrain_check  # noqa: E402
from steering_check import check as steering_check  # noqa: E402
from reference_check import check as reference_check  # noqa: E402
from convert_frame import frame_findings  # noqa: E402
import assemble as _asm  # noqa: E402
import collision_check as _col  # noqa: E402
import camera_check as _cam  # noqa: E402
import script_check as _scr  # noqa: E402
import setup_check as _setup  # noqa: E402
import variant_check as _variant  # noqa: E402

try:
    from jsonschema import Draft7Validator
except ImportError:
    print("Error: jsonschema is not installed.  Run:  pip install jsonschema")
    sys.exit(1)


# ── helpers ──────────────────────────────────────────────────────────────────

def load_json(path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


from svj.safecheck import guarded  # noqa: E402
from svj.loader import _resolve_refs  # noqa: E402
from svj import hygiene  # noqa: E402

multiaxle_check = guarded("multi-axle", multiaxle_check)
drivetrain_check = guarded("drivetrain", drivetrain_check)
multibody_check = guarded("multibody", multibody_check)
engine_check = guarded("engine", engine_check)
powertrain_check = guarded("powertrain", powertrain_check)
constraints_check = guarded("constraints", constraints_check)
steering_check = guarded("steering", steering_check)
reference_check = guarded("reference", reference_check)


def _is_ref_error(err) -> bool:
    """True if this error (or its cause) is an unresolvable external $ref."""
    for candidate in (err, err.cause):
        if candidate is None:
            continue
        n = type(candidate).__name__
        if "RefResolution" in n or "Unresolvable" in n or "URLError" in n:
            return True
    return False


def validate_file(svj_path: str, schema: dict, strict: bool) -> bool:
    print(f"\nValidating: {svj_path}")
    print("=" * 60)

    try:
        doc = load_json(svj_path)
    except (json.JSONDecodeError, FileNotFoundError) as e:
        print(f"  ERROR  Cannot load file: {e}")
        return False

    # Strip $id so RefResolver doesn't try to fetch a urn: URI over the network.
    # All refs in the schema are internal (#/definitions/...) and resolve fine
    # against the in-memory schema object without an $id anchor.
    schema_local = copy.deepcopy(schema)
    schema_local.pop("$id", None)

    errors   = []
    warnings = []

    if (doc.get("_metadata") or {}).get("specification") == "SVJ-OVERRIDE":   # §3.4: check what it resolves to
        from validate_override import resolve
        resolved, problems = resolve(svj_path, doc)
        if problems:
            for e in problems:
                print(f"  ERROR  {e}")
            print(f"  FAILED {len(problems)} override error(s)")
            return False
        print(f"  override of {doc['_metadata']['base']}: validating the resolved document")
        doc = resolved

    try:                                                        # modular files (§3.2)
        doc = _resolve_refs(doc, Path(svj_path).resolve().parent, set())
    except Exception as e:                                       # noqa: BLE001
        print(f"  ERROR  cannot resolve $ref: {e}")
        print("  FAILED 1 error(s)")
        return False

    if (doc.get("_metadata") or {}).get("format") == "svj-combination":
        return _validate_combination(svj_path, doc, schema, schema_local, strict)

    with _warnings.catch_warnings():
        _warnings.simplefilter("ignore")
        validator = Draft7Validator(schema_local)
        for err in validator.iter_errors(doc):
            if _is_ref_error(err):
                continue   # skip unresolvable external refs (e.g. tire sub-schemas)
            path_str = " → ".join(str(p) for p in err.absolute_path) if err.absolute_path else "<root>"
            errors.append(f"[{path_str}] {err.message}")

    # NaN, misspelt keys, units, reserved ids, asset paths
    hy_errors, hy_warnings = guarded("hygiene", hygiene.check)(doc)
    errors.extend(hy_errors)
    warnings.extend(hy_warnings)

    # Multi-axle cross-reference rules (spec §23.7)
    ma_errors, ma_warnings = multiaxle_check(doc)
    errors.extend(ma_errors)
    warnings.extend(ma_warnings)

    # Differential control rules (spec §10.6.1, §10.8.1)
    dt_errors, dt_warnings = drivetrain_check(doc)
    errors.extend(dt_errors)
    warnings.extend(dt_warnings)

    # Multibody topology cross-references (proposals/svj_multibody_topology_proposal.md)
    mb_errors, mb_warnings = multibody_check(doc)
    errors.extend(mb_errors)
    warnings.extend(mb_warnings)

    # Engine declaration for sound simulation (spec §10.3.2)
    en_errors, en_warnings = engine_check(doc)
    errors.extend(en_errors)
    warnings.extend(en_warnings)

    # Axis frame: heights against the declared frame (spec §2.1)
    warnings.extend(frame_findings(doc))

    # Part-load engine torque, shift points, torque converter (spec §10.3.6, §10.4.1, §10.5.2)
    pw_errors, pw_warnings = powertrain_check(doc)
    errors.extend(pw_errors)
    warnings.extend(pw_warnings)

    # Movable parts: constraints, poses (spec §24)
    ct_errors, ct_warnings = constraints_check(doc)
    errors.extend(ct_errors)
    warnings.extend(ct_warnings)

    # Steering: ratios, steering wheel placement, the wheel -> gear chain (spec §8.7)
    sg_errors, sg_warnings = steering_check(doc)
    errors.extend(sg_errors)
    warnings.extend(sg_warnings)

    # Reference pose, springs, mass properties, brakes, bushings, aero (spec §7.2.3, §7.4, §12.6, §13.3, §24)
    rf_errors, rf_warnings = reference_check(doc)
    errors.extend(rf_errors)
    warnings.extend(rf_warnings)

    # Collision proxies (spec §28)
    col_errors, col_warnings = guarded("collision", _col.check)(doc)
    errors.extend(col_errors)
    warnings.extend(col_warnings)

    # Camera positions (spec §31)
    cam_errors, cam_warnings = guarded("camera", _cam.check)(doc)
    errors.extend(cam_errors)
    warnings.extend(cam_warnings)

    # Controller scripts (spec §32); a `uri` is read from the folder of the file
    scr_errors, scr_warnings = guarded("script", _scr.check)(doc, str(Path(svj_path).resolve().parent))
    errors.extend(scr_errors)
    warnings.extend(scr_warnings)

    # Adjustments and setups (spec §29): ranges, paths, and every setup must still validate once applied
    su_errors, su_warnings = guarded("setup", _setup.check)(doc)
    errors.extend(su_errors)
    warnings.extend(su_warnings)
    if not su_errors:
        for st in doc.get("setups") or []:
            applied = _setup.apply_setup(doc, st["id"])
            for err in validator.iter_errors(applied):
                if not _is_ref_error(err):
                    path_str = " → ".join(str(p) for p in err.absolute_path) if err.absolute_path else "<root>"
                    errors.append(f"setup '{st['id']}': [{path_str}] {err.message}")
            c_e, c_w = constraints_check(applied)
            errors.extend(f"setup '{st['id']}': {e}" for e in c_e)

    # Variants (spec §29.5): every variant, applied, must be a valid file of its own
    va_errors, va_warnings = guarded("variant", _variant.check)(doc)
    errors.extend(va_errors)
    warnings.extend(va_warnings)
    if not va_errors:
        for vr in doc.get("variants") or []:
            applied = _variant.apply_variant(doc, vr["id"])
            for err in validator.iter_errors(applied):
                if not _is_ref_error(err):
                    path_str = " → ".join(str(p) for p in err.absolute_path) if err.absolute_path else "<root>"
                    errors.append(f"variant '{vr['id']}': [{path_str}] {err.message}")
            for fn in (multiaxle_check, drivetrain_check, multibody_check, engine_check, powertrain_check, constraints_check,
                       steering_check, reference_check, guarded("setup", _setup.check)):
                v_e, _v_w = fn(applied)
                errors.extend(f"variant '{vr['id']}': {e}" for e in v_e)

    # Attachments: interfaces and fitted units (spec §27)
    if doc.get("interfaces"):
        i_errors, i_warnings = _asm.check_interfaces(doc)
        errors.extend(i_errors)
        warnings.extend(i_warnings)
    if doc.get("attachments") and not errors:
        try:
            comb = _asm.combination_from_vehicle(doc, str(Path(svj_path).resolve().parent))
            c_errors, c_warnings = _asm.check_combination(comb)
            errors.extend(c_errors)
            warnings.extend(c_warnings)
            if not c_errors:
                composite, _notes = _asm.assemble(comb)
                a_errors, a_warnings = constraints_check(composite)
                c_e, c_w = _col.check(composite)
                a_errors, a_warnings = a_errors + c_e, a_warnings + c_w
                errors.extend(f"assembled: {e}" for e in a_errors)
                warnings.extend(f"assembled: {w}" for w in a_warnings)
        except (OSError, json.JSONDecodeError) as e:
            errors.append(f"attachments: cannot load a unit file: {e}")

    # Deprecation: the corner-based suspension section (spec §25)
    if isinstance(doc.get("suspension"), dict):
        warnings.append("suspension: the corner-based suspension section is deprecated since 0.100; "
                        "migrate it with tools/migrate_suspension.py (spec §25)")

    # Version advisory
    version = doc.get("_metadata", {}).get("version", "unknown")
    if version not in ("0.99", "0.99.1", "0.99.2", "0.99.3", "0.99.4", "0.99.5", "0.99.6", "0.99.7", "0.99.8", "0.100", "0.101", "0.102", "0.103", "0.104", "0.105", "0.106", "0.107", "0.108", "0.109", "0.110", "0.111", "0.112", "0.113", "0.114", "0.115", "0.116", "0.117", "0.118", "0.119", "0.120", "0.120.1", "0.121", "0.122", "0.122.1"):
        warnings.append(
            f"_metadata.version is '{version}' — current spec is '0.122.1' "
            "(validator and schema corrections)"
        )

    for w in warnings:
        print(f"  WARN   {w}")
    for e in errors:
        print(f"  ERROR  {e}")

    if not errors and not warnings:
        print(f"  OK     Valid SVJ {version}")
    elif not errors:
        print(f"  OK     Valid SVJ {version} — {len(warnings)} warning(s)")
    else:
        print(f"  FAILED {len(errors)} error(s)")

    return len(errors) == 0 and (not strict or len(warnings) == 0)


def _validate_combination(svj_path, doc, schema, schema_local, strict):
    """A *.svj-combination.json file (spec §27.3): schema, units and connections, then the assembled composite."""
    errors, warnings = [], []
    comb_schema_path = Path(__file__).resolve().parent.parent / "schema" / "svj-combination.schema.json"
    with _warnings.catch_warnings():
        _warnings.simplefilter("ignore")
        if comb_schema_path.exists():
            cs = load_json(str(comb_schema_path))
            cs.pop("$id", None)
            for err in Draft7Validator(cs).iter_errors(doc):
                if _is_ref_error(err):
                    continue
                path_str = " > ".join(str(p) for p in err.absolute_path) if err.absolute_path else "<root>"
                errors.append(f"[{path_str}] {err.message}")
    n_units = 0
    if not errors:
        try:
            comb = _asm.combination_from_file(svj_path)
            n_units = len(comb["units"])
            c_errors, c_warnings = _asm.check_combination(comb)
            errors.extend(c_errors)
            warnings.extend(c_warnings)
            if not c_errors:
                composite, _notes = _asm.assemble(comb)
                a_errors, a_warnings = constraints_check(composite)
                c_e, c_w = _col.check(composite)
                a_errors, a_warnings = a_errors + c_e, a_warnings + c_w
                errors.extend(f"assembled: {e}" for e in a_errors)
                warnings.extend(f"assembled: {w}" for w in a_warnings)
                with _warnings.catch_warnings():
                    _warnings.simplefilter("ignore")
                    for err in Draft7Validator(schema_local).iter_errors(composite):
                        if not _is_ref_error(err):
                            path_str = " > ".join(str(p) for p in err.absolute_path) if err.absolute_path else "<root>"
                            errors.append(f"assembled: [{path_str}] {err.message}")
        except (OSError, json.JSONDecodeError) as e:
            errors.append(f"cannot load a unit file: {e}")
    for w in warnings:
        print(f"  WARN   {w}")
    for e in errors:
        print(f"  ERROR  {e}")
    version = (doc.get("_metadata") or {}).get("version", "unknown")
    if not errors and not warnings:
        print(f"  OK     Valid SVJ combination {version} ({n_units} units)")
    elif not errors:
        print(f"  OK     Valid SVJ combination {version} - {len(warnings)} warning(s)")
    else:
        print(f"  FAILED {len(errors)} error(s)")
    return len(errors) == 0 and (not strict or len(warnings) == 0)


# ── main ─────────────────────────────────────────────────────────────────────

def main():
    for _stream in (sys.stdout, sys.stderr):                # a cp1252 console cannot print arrows or dashes
        try:
            _stream.reconfigure(errors="replace")
        except Exception:
            pass
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)

    strict     = "--strict" in args
    schema_arg = None
    files      = []

    i = 0
    while i < len(args):
        if args[i] == "--schema":
            i += 1
            if i < len(args):
                schema_arg = args[i]
        elif not args[i].startswith("--"):
            files.append(args[i])
        i += 1

    if not files:
        print("Error: no input file(s) specified.")
        sys.exit(1)

    if schema_arg:
        schema_path = Path(schema_arg)
    else:
        script_dir  = Path(__file__).resolve().parent
        schema_path = script_dir.parent / "schema" / "svj.schema.json"

    if not schema_path.exists():
        print(f"Error: schema not found at {schema_path}")
        sys.exit(1)

    try:
        schema = load_json(str(schema_path))
    except Exception as e:
        print(f"Error: cannot load schema: {e}")
        sys.exit(1)

    all_passed = True
    for f in files:
        if not validate_file(f, schema, strict):
            all_passed = False

    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
