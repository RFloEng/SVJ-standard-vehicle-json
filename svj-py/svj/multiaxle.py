"""
SVJ Multi-Axle Consistency Checker (v0.99)
===========================================
Cross-reference rules for multi-axle vehicles that JSON Schema cannot express
(spec §23.7). Used automatically by tools/validate.py; can also run standalone.

svj-py ships an identical copy as svj/multiaxle.py — keep the two files in sync
(tests/test_vehicle.py::test_multiaxle_checker_in_sync enforces it).

Usage:
    python tools/multiaxle_check.py <file.svj.json> [file2 ...]
"""

import json
import re
import sys

LEGACY = {"FL": "A1L", "FR": "A1R", "RL": "A2L", "RR": "A2R"}
A_CORNER = re.compile(r"^A([1-9][0-9]?)(L|R|C)$")
NEEDS_AXLE_BODY = {"torsion_beam", "solid_axle", "de_dion", "parallelogram", "pendulum_axle"}
LINK_PATH = re.compile(r"^([A-Z0-9]+)\.links\.([A-Za-z0-9_]+)$")


def _corner_keys(obj):
    return [k for k in (obj or {}) if not k.startswith(("x_", "_"))]


def canonical(key):
    """FL -> A1L etc.; A-keys unchanged."""
    return LEGACY.get(key, key)


def _pseudo_suspension(doc):
    """A corner-shaped view of the unified model (wheel_stations + constraints) so every rule below applies to it."""
    stations = [s for s in doc.get("wheel_stations") or [] if isinstance(s, dict) and isinstance(s.get("id"), str)]
    cons = [c for c in doc.get("constraints") or [] if isinstance(c, dict)]
    body_ids = [b.get("id") for b in (doc.get("chassis") or {}).get("mass_bodies", []) if isinstance(b, dict) and isinstance(b.get("id"), str)]
    shared = {}
    for s in stations:
        shared.setdefault(s.get("upright_body"), []).append(s["id"])
    out = {}
    for s in stations:
        sfx = re.sub(r"[^a-z0-9_]+", "_", s["id"].lower()).strip("_")
        spring = next((c for c in cons if c.get("type") == "spring" and str(c.get("id", "")).startswith("spring_") and str(c["id"]).endswith(sfx)), None)
        spring = spring or next((c for c in cons if c.get("type") == "spring" and
                                 (str(c.get("id", "")).endswith("_" + sfx) or
                                  any(str(c.get(k, "")).endswith("_" + sfx) for k in ("body_a", "body_b")))), None)
        topo = {"links": [{"name": b[: -len(sfx) - 1]} for b in body_ids if b.endswith("_" + sfx)]}
        if len(shared.get(s.get("upright_body"), [])) > 1:
            topo["axle_body"] = {"id": s.get("upright_body")}
        out[s["id"]] = {"topology": topo, "wheel": s.get("wheel") or {},
                        "spring": ({"type": spring.get("spring_type"), "coupling_ref": spring.get("coupling_ref") or s.get("coupling_ref")} if spring
                   else {"type": "none", "coupling_ref": s.get("coupling_ref")})}
    return out


def check(doc):
    errors, warnings = [], []
    susp = doc.get("suspension")
    if not isinstance(susp, dict) and isinstance(doc.get("wheel_stations"), list):
        susp = _pseudo_suspension(doc)
    corners = _corner_keys(susp) if isinstance(susp, dict) else []

    # ── 1. naming form ──────────────────────────────────────────────────────
    legacy = [k for k in corners if k in LEGACY]
    a_form = [k for k in corners if A_CORNER.match(k)]
    if legacy and a_form:
        errors.append(f"suspension mixes legacy corner names {sorted(legacy)} with A-notation {sorted(a_form)} (§23.1)")
    if legacy and len(legacy) != 4:
        errors.append(f"legacy corner names require all of FL/FR/RL/RR; found {sorted(legacy)} (§23.1)")

    canon = {canonical(k): k for k in corners}          # canonical -> as written
    axle_sides = {}
    for c in canon:
        m = A_CORNER.match(c)
        if m:
            axle_sides.setdefault(int(m.group(1)), set()).add(m.group(2))

    # ── 2. axle numbering & sides ──────────────────────────────────────────
    if axle_sides:
        n_max = max(axle_sides)
        missing = [n for n in range(1, n_max + 1) if n not in axle_sides]
        if missing:
            errors.append(f"axle numbering must be contiguous from A1; missing {['A%d' % n for n in missing]} (§23.1)")
        for n, sides in sorted(axle_sides.items()):
            if "C" in sides and sides & {"L", "R"}:
                errors.append(f"A{n} has both a centreline wheel (C) and side wheels (L/R) (§23.1)")
            elif sides in ({"L"}, {"R"}):
                warnings.append(f"A{n} has only side {''.join(sides)}; asymmetric axle — intended? (§23.1)")

    # ── 3. axles[] metadata ────────────────────────────────────────────────
    axles = doc.get("axles") or []
    axle_ids = [a.get("id") for a in axles]
    if len(axle_ids) != len(set(axle_ids)):
        errors.append("axles[] contains duplicate ids")
    for aid in axle_ids:
        if aid and axle_sides and int(aid[1:]) not in axle_sides:
            errors.append(f"axles[] entry {aid} has no corners in suspension")
    if axle_sides and axles:
        for n in axle_sides:
            if f"A{n}" not in axle_ids:
                warnings.append(f"A{n} has corners but no axles[] entry")
    if axle_sides and len(axle_sides) > 2 and not axles:
        warnings.append("vehicle has more than 2 axles but no axles[] metadata (§23.2)")
    xs = [a["position_x"] for a in sorted(axles, key=lambda a: int(a["id"][1:])) if "position_x" in a]
    if any(b >= a for a, b in zip(xs, xs[1:])):
        warnings.append("axles[].position_x should decrease from A1 rearwards (X forward) (§23.2)")
    for a in axles:
        if a.get("lift") and not a.get("liftable"):
            warnings.append(f"{a['id']} has a lift block but liftable is not true")

    def axle_exists(aid):
        if not corners:                                        # no stations: axles[] is all there is to check against
            return aid in axle_ids
        return bool(axle_sides) and aid[1:].isdigit() and int(aid[1:]) in axle_sides

    def corner_exists(key):
        return canonical(key) in canon

    # ── 4. per-corner rules ───────────────────────────────────────────────
    beam_axles = {}
    for key in corners:
        c = susp[key]
        topo = c.get("topology", {})
        stype = topo.get("system_type")
        if stype in NEEDS_AXLE_BODY and "axle_body" not in topo:
            warnings.append(f"suspension.{key}: system_type '{stype}' expects topology.axle_body (§9.2.4)")
        if stype == "pendulum_axle" and "pendulum_pivot" not in topo.get("axle_body", {}):
            warnings.append(f"suspension.{key}: pendulum_axle should define axle_body.pendulum_pivot (§9.2.1)")
        if "axle_body" in topo:
            m = A_CORNER.match(canonical(key))
            if m:
                beam_axles.setdefault(topo["axle_body"].get("id"), set()).add(int(m.group(1)))

        wheel = c.get("wheel") if isinstance(c.get("wheel"), dict) else {}
        mult = wheel.get("multiplicity", 1)
        if not isinstance(mult, int) or isinstance(mult, bool) or mult < 1:
            errors.append(f"suspension.{key}.wheel: multiplicity must be a positive integer, not {mult!r} (§23.4)")
            mult = 1
        pos = wheel.get("positions")
        if pos is not None and not isinstance(pos, list):
            errors.append(f"suspension.{key}.wheel: positions must be a list (§23.4)")
            pos = None
        if pos is not None and len(pos) != mult:
            errors.append(f"suspension.{key}.wheel: positions has {len(pos)} entries but multiplicity is {mult} (§23.4)")
        if mult > 1 and pos is None and "dual_spacing" not in wheel:
            warnings.append(f"suspension.{key}.wheel: multiplicity {mult} without positions or dual_spacing (§23.4)")

        spring = c.get("spring", {})
        cref = spring.get("coupling_ref")
        if spring.get("type") == "none" and not cref:
            warnings.append(f"suspension.{key}.spring: type 'none' without coupling_ref — station is unsprung (§9.3)")
        if cref and cref not in {s.get("id") for s in doc.get("suspension_couplings") or []}:
            errors.append(f"suspension.{key}.spring.coupling_ref '{cref}' does not match any suspension_couplings id")

    for bid, ax in beam_axles.items():
        if len(ax) > 1:
            errors.append(f"axle_body '{bid}' is shared by corners of different axles {sorted('A%d' % n for n in ax)}; use suspension_couplings for inter-axle links (§23.5)")

    # ── 5. couplings ──────────────────────────────────────────────────────
    ids = set()
    for i, cp in enumerate(doc.get("suspension_couplings") or []):
        where = f"suspension_couplings[{i}] ('{cp.get('id')}')"
        if cp.get("id") in ids:
            errors.append(f"{where}: duplicate id")
        ids.add(cp.get("id"))
        for aid in cp.get("axle_refs", []):
            if not axle_exists(aid):
                errors.append(f"{where}: axle_ref {aid} not present in suspension")
        side = cp.get("side")
        for aid in cp.get("axle_refs", []):
            if side in ("L", "R", "C") and axle_exists(aid) and side not in axle_sides[int(aid[1:])]:
                errors.append(f"{where}: {aid} has no side {side}")
        for con in cp.get("connections", []):
            if not corner_exists(con.get("corner_ref", "")):
                errors.append(f"{where}: connection corner_ref {con.get('corner_ref')} not present in suspension")
        for mem in cp.get("members", []):
            if not corner_exists(mem):
                errors.append(f"{where}: member {mem} not present in suspension")
                continue
            stype = susp[canon[canonical(mem)]].get("spring", {}).get("type")
            if cp["type"] == "pneumatic_circuit" and stype != "air":
                warnings.append(f"{where}: member {mem} spring type is '{stype}', expected 'air'")
            if cp["type"] == "hydraulic_circuit" and stype not in ("hydraulic", "hydropneumatic"):
                warnings.append(f"{where}: member {mem} spring type is '{stype}', expected hydraulic/hydropneumatic")
        for path in cp.get("torque_rod_refs", []):
            m = LINK_PATH.match(path)
            if not m or not corner_exists(m.group(1)):
                errors.append(f"{where}: torque_rod_ref '{path}' does not resolve to a corner")
                continue
            links = susp[canon[canonical(m.group(1))]].get("topology", {}).get("links", [])
            if m.group(2) not in {l.get("name") for l in links}:
                errors.append(f"{where}: torque_rod_ref '{path}' — no link named '{m.group(2)}'")
        if cp.get("type") in ("walking_beam", "trunnion_spring") and len(cp.get("axle_refs", [])) != 2:
            warnings.append(f"{where}: {cp['type']} normally couples exactly 2 axles")

    # ── 6. steering ───────────────────────────────────────────────────────
    steering = doc.get("steering") or {}
    steered = {a["id"] for a in axles if a.get("steered")}
    prim = steering.get("axle_ref")
    if prim and not axle_exists(prim):
        errors.append(f"steering.axle_ref {prim} not present in suspension")
    for extra in steering.get("additional_axles", []):
        aid = extra.get("axle_ref", "")
        if not axle_exists(aid):
            errors.append(f"steering.additional_axles: {aid} not present in suspension")
        elif axles and aid not in steered:
            warnings.append(f"steering.additional_axles: {aid} is not marked steered in axles[]")
        if aid == (prim or "A1"):
            errors.append(f"steering.additional_axles: {aid} is the primary steered axle")

    # ── 7. corner-keyed objects elsewhere ─────────────────────────────────
    for label, obj in (("chassis.mass_unsprung_per_corner", (doc.get("chassis") or {}).get("mass_unsprung_per_corner")),
                       ("powertrain.half_shafts", (doc.get("powertrain") or {}).get("half_shafts"))):
        for k in _corner_keys(obj):
            if corners and not corner_exists(k):
                errors.append(f"{label}.{k} has no matching suspension corner")
            if corners and ((k in LEGACY) != bool(legacy)):
                errors.append(f"{label}.{k} uses a different naming form than suspension (§23.1)")
    for dfl in (doc.get("powertrain") or {}).get("differentials", []):
        if dfl.get("axle_ref") and not axle_exists(dfl["axle_ref"]):
            errors.append(f"powertrain.differentials '{dfl.get('id')}': axle_ref {dfl['axle_ref']} not present")

    # ── 8. axle groups (v0.99.1) ──────────────────────────────────────────
    groups = doc.get("axle_groups") or []
    gids = [g.get("id") for g in groups]
    if len(gids) != len(set(gids)):
        errors.append("axle_groups contains duplicate ids (§23.2.1)")
    seen_in = {}
    for g in groups:
        for aid in g.get("axle_refs", []):
            if not axle_exists(aid):
                errors.append(f"axle_groups '{g.get('id')}': axle_ref {aid} not present in suspension")
            if aid in seen_in:
                warnings.append(f"axle {aid} is in more than one axle group ('{seen_in[aid]}', '{g.get('id')}') (§23.2.1)")
            seen_in.setdefault(aid, g.get("id"))

    ch = doc.get("chassis") or {}
    trailer = (doc.get("vehicle_info") or {}).get("vehicle_class") in ("trailer", "semi_trailer")
    kerb = [g["kerb_load"] for g in groups if isinstance(g.get("kerb_load"), (int, float))]
    if kerb and len(kerb) == len(groups) and ch.get("mass_total") and not trailer:
        total = ch["mass_total"] * 9.80665
        if abs(sum(kerb) - total) > 0.03 * total:
            warnings.append(f"axle_groups kerb_load sum {sum(kerb):.0f} N differs from mass_total × g {total:.0f} N by more than 3 % (§23.2.1)")

    # ── 9. wheelbase definition (§23.6) ───────────────────────────────────
    pos = {a["id"]: a["position_x"] for a in axles if isinstance(a.get("position_x"), (int, float))}
    ref = ch.get("wheelbase_reference", "last_axle")

    def centre(ident):
        if ident in pos:
            return pos[ident]
        g = next((g for g in groups if g.get("id") == ident), None)
        if g and g.get("axle_refs") and all(a in pos for a in g["axle_refs"]):
            return sum(pos[a] for a in g["axle_refs"]) / len(g["axle_refs"])
        return None

    if ref == "explicit":
        f, t = ch.get("wheelbase_from"), ch.get("wheelbase_to")
        if not f or not t:
            errors.append("chassis.wheelbase_reference 'explicit' requires wheelbase_from and wheelbase_to (§23.6)")
        elif pos and (centre(f) is None or centre(t) is None):
            errors.append(f"chassis.wheelbase_from/to '{f}'/'{t}' do not resolve to axles or axle_groups with position_x (§23.6)")

    if len(pos) >= 2 and "wheelbase" in ch and ref != "theoretical":
        order = sorted(pos, key=lambda a: int(a[1:]))
        xs_sorted = [pos[a] for a in order]
        def group_of(aid):
            g = next((g for g in groups if aid in g.get("axle_refs", [])), None)
            if g:
                return sorted(g["axle_refs"], key=lambda a: int(a[1:]))
            gaps = [xs_sorted[i] - xs_sorted[i + 1] for i in range(len(xs_sorted) - 1)]
            cut = gaps.index(max(gaps)) + 1
            return order[:cut] if aid in order[:cut] else order[cut:]
        front, rear = group_of(order[0]), group_of(order[-1])
        mean = lambda ids: sum(pos[a] for a in ids if a in pos) / len(ids)
        expected = {
            "last_axle": xs_sorted[0] - xs_sorted[-1],
            "bogie_centre": xs_sorted[0] - mean(rear),
            "bogie_centres": mean(front) - mean(rear),
            "first_rear_axle": pos[front[-1]] - pos[rear[0]] if front[-1] in pos and rear[0] in pos else None,
        }.get(ref)
        if ref == "explicit" and centre(ch.get("wheelbase_from", "")) is not None and centre(ch.get("wheelbase_to", "")) is not None:
            expected = centre(ch["wheelbase_from"]) - centre(ch["wheelbase_to"])
        if expected is not None and abs(expected - ch["wheelbase"]) > 0.01:
            warnings.append(f"chassis.wheelbase {ch['wheelbase']} differs from the '{ref}' distance {expected:.3f} computed from axles[].position_x (§23.6)")

    return errors, warnings


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    ok = True
    for path in argv:
        with open(path, encoding="utf-8") as f:
            errs, warns = check(json.load(f))
        print(f"\nMulti-axle check: {path}")
        for w in warns:
            print(f"  WARN   {w}")
        for e in errs:
            print(f"  ERROR  {e}")
        if not errs:
            print("  OK")
        ok = ok and not errs
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
