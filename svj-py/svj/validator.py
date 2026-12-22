"""
SVJ schema + consistency validation.

Wraps jsonschema Draft-07 validation and adds SVJ-specific cross-field checks.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from svj.drivetrain import check as drivetrain_check
from svj.engine import check as engine_check
from svj.powertrain import check as powertrain_check
from svj.steeringcheck import check as steering_check
from svj.referencecheck import check as reference_check
from svj.frame import frame_findings
from svj.multiaxle import check as multiaxle_check
from svj.constraints import check as constraints_check
from svj.setups import check as setups_check
from svj.variants import check as variants_check
from svj.multibody import check as multibody_check
from svj.safecheck import guarded

multiaxle_check = guarded("multiaxle", multiaxle_check)
drivetrain_check = guarded("drivetrain", drivetrain_check)
multibody_check = guarded("multibody", multibody_check)
engine_check = guarded("engine", engine_check)
powertrain_check = guarded("powertrain", powertrain_check)
steering_check = guarded("steering", steering_check)
reference_check = guarded("reference", reference_check)
constraints_check = guarded("constraints", constraints_check)
setups_check = guarded("setups", setups_check)
variants_check = guarded("variants", variants_check)
from svj.vehicle import STATION_RE


def validate_findings(
    data: dict[str, Any],
    schema_path: str | Path | None = None,
    schema: dict | None = None,
    base_dir: str | None = None,
) -> tuple[list[str], list[str]]:
    """Validate an SVJ document and keep errors apart from warnings.

    Errors are schema violations and the errors the check modules report (the same
    split tools/validate.py prints as ERROR and WARN). Everything else is a warning.

    Args:
        data: Parsed SVJ dict.
        schema_path: Path to svj.schema.json. If None, only consistency checks run.
        schema: Pre-loaded schema dict. Takes precedence over schema_path.
        base_dir: Folder of the file, to read the scripts its `uri` names.

    Returns:
        (errors, warnings). An empty errors list means the file is valid.
    """
    errors: list[str] = []

    # Schema validation
    if schema is None and schema_path is not None:
        schema_path = Path(schema_path)
        if schema_path.exists():
            with open(schema_path, encoding="utf-8") as f:
                schema = json.load(f)

    if schema is not None:
        errors.extend(_schema_validate(data, schema))

    # Consistency checks
    try:
        c_errors, c_warnings = _consistency_checks(data, base_dir)
    except (TypeError, AttributeError, KeyError, ValueError, IndexError) as e:
        if not errors:
            raise                       # a valid file must not crash a check: that is a bug in the check
        return errors, [f"consistency: the cross-field checks were skipped, the data does not follow the schema ({type(e).__name__}: {e})"]
    errors.extend(c_errors)
    return errors, c_warnings


def validate(
    data: dict[str, Any],
    schema_path: str | Path | None = None,
    schema: dict | None = None,
) -> list[str]:
    """Validate an SVJ document against the schema and consistency rules.

    Args:
        data: Parsed SVJ dict.
        schema_path: Path to svj.schema.json. If None, only consistency checks run.
        schema: Pre-loaded schema dict. Takes precedence over schema_path.

    Returns:
        List of error and warning strings together. Empty list = nothing to report.
        Use validate_findings() to get them apart.
    """
    errors, warnings = validate_findings(data, schema_path=schema_path, schema=schema)
    return errors + warnings


def bundled_schema_path() -> Path:
    """The copy of svj.schema.json shipped inside the package."""
    return Path(__file__).resolve().parent / "svj.schema.json"


def find_schema(near_path: Path | None = None) -> Path | None:
    """Locate svj.schema.json near a file, else the copy shipped inside the package."""
    candidates = []
    if near_path is not None:
        candidates = [
            near_path.parent / "svj.schema.json",
            near_path.parent.parent / "schema" / "svj.schema.json",
            near_path.parent / "schema" / "svj.schema.json",
        ]
    candidates.append(bundled_schema_path())          # last resort: the copy inside the package
    for c in candidates:
        if c.exists():
            return c
    return None


def _schema_validate(data: dict, schema: dict) -> list[str]:
    """JSON Schema Draft-07 validation."""
    try:
        from jsonschema import Draft7Validator
    except ImportError:
        return ["jsonschema not installed — run: pip install jsonschema"]

    validator = Draft7Validator(schema)
    errors = []
    for e in validator.iter_errors(data):
        path = ".".join(str(p) for p in e.absolute_path)
        errors.append(f"schema: {path}: {e.message}" if path else f"schema: {e.message}")
    return errors


def _consistency_checks(data: dict, base_dir: str | None = None) -> tuple[list[str], list[str]]:
    """Cross-field consistency checks beyond what the schema can express. Returns (errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []

    chassis = data.get("chassis", {})

    # ── Mass consistency ──
    bodies = chassis.get("mass_bodies", [])
    unsprung = chassis.get("mass_unsprung_per_corner", {})
    if bodies and unsprung:
        body_sum = sum(b["mass"] for b in bodies if isinstance(b, dict) and "mass" in b)
        unsprung_sum = sum(v for k, v in unsprung.items() if isinstance(v, (int, float)))
        if data.get("wheel_stations"):
            unsprung_sum = 0.0            # unified suspension (spec 25): uprights, arms and wheels are bodies; the per-corner figures are a summary
        total_computed = body_sum + unsprung_sum
        total_stated = chassis.get("mass_total", 0)
        if total_stated and chassis.get("mass_bodies_complete") is True and abs(total_computed - total_stated) > 1.0:
            warnings.append(
                f"consistency: mass_bodies({body_sum:.1f}) + unsprung({unsprung_sum:.1f}) "
                f"= {total_computed:.1f} ≠ mass_total({total_stated:.1f}) (mass_bodies_complete is true)"
            )
        elif total_stated and total_computed > total_stated + 1.0:
            warnings.append(
                f"consistency: mass_bodies({body_sum:.1f}) + unsprung({unsprung_sum:.1f}) "
                f"= {total_computed:.1f} exceeds mass_total({total_stated:.1f})"
            )

    # ── CG position ──
    cg = chassis.get("center_of_gravity", [])
    wheelbase = chassis.get("wheelbase", 0)
    if cg and len(cg) >= 1 and wheelbase > 0:
        cg_x = cg[0]
        # Trailers carry part of their weight on the king-pin / drawbar ahead of A1 (§23.1)
        trailer = data.get("vehicle_info", {}).get("vehicle_class") in ("semi_trailer", "trailer")
        if cg_x > 0 and not trailer:
            warnings.append(
                f"consistency: CG.x={cg_x} is positive — should be negative "
                f"(behind front axle, X forward from the front axle, spec 2.1)"
            )
        if cg_x < -wheelbase:
            warnings.append(
                f"consistency: CG.x={cg_x} is behind rear axle "
                f"(beyond -wheelbase={-wheelbase})"
            )

    # ── ARB consistency ──
    susp = data.get("suspension", {})
    if susp:
        warnings.append("suspension: the corner-based suspension section is deprecated since 0.100; migrate it with tools/migrate_suspension.py (spec §25)")
    elif data.get("wheel_stations"):
        susp = {s["id"]: s for s in data["wheel_stations"] if isinstance(s, dict) and isinstance(s.get("id"), str)}
    stations = [k for k in susp if STATION_RE.match(k)]
    arb_map: dict[str, float] = {}
    for corner in stations:
        arb = susp.get(corner, {}).get("arb", {})
        if "bar_id" in arb and "bar_rate" in arb:
            bid = arb["bar_id"]
            rate = arb["bar_rate"]
            if bid in arb_map and arb_map[bid] != rate:
                warnings.append(
                    f"consistency: ARB '{bid}' rate mismatch: {arb_map[bid]} vs {rate}"
                )
            arb_map[bid] = rate

    # ── Tire set_ref validation ──
    tire_sets = set(data.get("tires", {}).get("sets", {}).keys())
    if tire_sets:
        for corner in stations:
            c = susp.get(corner, {})
            def _set_ref(obj):
                t = obj if isinstance(obj, dict) else {}
                return t.get("set_ref", "")

            wheel = c.get("wheel") if isinstance(c.get("wheel"), dict) else {}
            positions = wheel.get("positions") if isinstance(wheel.get("positions"), list) else []
            refs = [_set_ref(c.get("tire")), _set_ref(wheel)]
            refs += [_set_ref((p or {}).get("tire") if isinstance(p, dict) else None) for p in positions]
            for ref in refs:
                if ref and (not isinstance(ref, str) or ref not in tire_sets):
                    warnings.append(
                        f"consistency: {corner} tire set_ref='{ref}' not in tires.sets"
                    )

    # ── Steering derived fields ──
    steering = data.get("steering", {})
    if "lock_to_lock" in steering and "overall_ratio" in steering:
        l2l = steering["lock_to_lock"]
        ratio = steering["overall_ratio"]
        if ratio > 0:
            expected_max = (l2l / 2) / ratio
            actual_max = steering.get("max_steer_angle")
            if actual_max and abs(actual_max - expected_max) > 0.01:
                warnings.append(
                    f"consistency: max_steer_angle={actual_max:.4f} "
                    f"≠ derived {expected_max:.4f}"
                )

    # ── Multi-axle cross-references (spec §23.7) ──
    ma_errors, _ma_warnings = multiaxle_check(data)
    errors.extend(f"multi-axle: {e}" for e in ma_errors)

    # ── Differential control (spec §10.6.1, §10.8.1) ──
    dt_errors, dt_warnings = drivetrain_check(data)
    errors.extend(f"drivetrain: {e}" for e in dt_errors)
    warnings.extend(f"drivetrain: {e}" for e in dt_warnings)

    # ── Multibody topology cross-references ──
    mb_errors, mb_warnings = multibody_check(data)
    errors.extend(f"multibody: {e}" for e in mb_errors)
    warnings.extend(f"multibody: {e}" for e in mb_warnings)

    # ── Engine declaration (spec §10.3.2) ──
    en_errors, en_warnings = engine_check(data)
    errors.extend(f"engine: {e}" for e in en_errors)
    warnings.extend(f"engine: {e}" for e in en_warnings)

    # ── Part-load engine torque, shift points, torque converter (spec §10.3.6) ──
    warnings.extend(frame_findings(data))
    pw_errors, pw_warnings = powertrain_check(data)
    errors.extend(f"powertrain: {e}" for e in pw_errors)
    warnings.extend(f"powertrain: {e}" for e in pw_warnings)

    # ── Steering: ratios, steering wheel placement, the wheel -> gear chain (spec §8.7) ──
    sg_errors, sg_warnings = steering_check(data)
    errors.extend(sg_errors)
    warnings.extend(sg_warnings)

    # ── Reference pose, springs, mass properties, brakes, bushings, aero ──
    rf_errors, _rf_warnings = reference_check(data)          # the findings of the warning kind are in tools/validate.py; a library load stops on errors only
    errors.extend(rf_errors)

    # ── Movable parts (spec §24) ──
    from svj import cameras, collision, hygiene, scripts
    from svj.safecheck import guarded
    for label, fn in (("hygiene", hygiene.check), ("collision", collision.check), ("camera", cameras.check),
                      ("script", lambda d: scripts.check(d, base_dir))):
        more_errors, more_warnings = guarded(label, fn)(data)
        errors.extend(more_errors)
        warnings.extend(more_warnings)
    ct_errors, ct_warnings = constraints_check(data)
    errors.extend(f"constraints: {e}" for e in ct_errors)
    warnings.extend(f"constraints: {e}" for e in ct_warnings)
    su_errors, su_warnings = setups_check(data)
    errors.extend(f"setups: {e}" for e in su_errors)
    warnings.extend(f"setups: {e}" for e in su_warnings)
    va_errors, va_warnings = variants_check(data)
    errors.extend(f"variants: {e}" for e in va_errors)
    warnings.extend(f"variants: {e}" for e in va_warnings)

    # ── Attachments: interfaces (spec §27) ──
    if data.get("interfaces"):
        from svj.assemble import check_interfaces
        i_errors, i_warnings = check_interfaces(data)
        errors.extend(f"interfaces: {e}" for e in i_errors)
        warnings.extend(f"interfaces: {e}" for e in i_warnings)

    return errors, warnings
