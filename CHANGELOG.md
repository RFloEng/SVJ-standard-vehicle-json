# SVJ Changelog

---

## Unreleased

| Area | Change |
|---|---|
| Spec / schema **v0.103** | **Adjustments and setups** (new §29). Additive. A file is one configuration; it can now say what can be changed and carry named alternatives. **`adjustments[]`**: a range (`min` / `max` / `step`) or a list of allowed `values` (with `labels`) on a `path`, or on several linked `paths` moved by one adjuster (left and right spring perches); **`setups[]`**: named `{path: value}` assignments; **`active_setup`**: the setup the file's own values correspond to. Paths address a value with `id` selectors: `constraints[spring_fl].preload`, `wheel_stations[FL].tire.pressure`, `anti_roll_bars[arb_front].bar_rate`, `tires.sets.front_205_45r17.pressure`. A setup names its values by path because a merge patch (override files, §3.4) cannot address one element of an array such as `constraints[]`. `_metadata.version` gains `0.103` |
| Tooling | New `tools/setup_check.py` (mirror `svj-py/svj/setups.py`, sync test): path parsing, `check()` (paths resolve; the file's values and every setup's values are inside their adjustments; unique ids; `active_setup` exists; warnings for undeclared, partly applied or off-grid values), `apply_setup()`, CLI `--apply id -o file`. `tools/validate.py` runs it and validates every setup applied (schema and constraint checks); accepts `0.103`. svj-py: `Vehicle.adjustments`, `.setups`, `.active_setup`, `.apply_setup(id)`; `validate()` reports the findings. 191 tests pass |
| Viewer v4.7 | **Setups & adjustments** card in the Overview: every adjustment with its current value (a label for a listed value), range or list and linked marker, and one button per setup that applies it to the loaded file (the corner view and poses are rebuilt) |
| Templates | `mazda_mx5_nd2_2024` declares 0.103 and carries 10 adjustments (spring preload, damper bump and rebound curve sets, anti-roll bar rates, tyre pressures; left and right linked) and two setups, `road` (the file's values, `active_setup`) and `track`. Illustrative estimates (`_est`), not a Mazda recommendation |
| Migration (lossless) | `tools/migrate_suspension.py` (and mirror) no longer collapses a two-pivot arm into one `revolute` joint at the first pickup: every wishbone, semi-trailing and trailing arm with two inboard points becomes **two `spherical` joints at the real pickups** (`ball_<arm>_inboard_1` / `_2`), each with its own bushing (`bushings[i]`); a third and further inboard point is kept as marker `pickup_<n>`. The old link's other data is kept: `inertia`, `mass_distribution`, `_est`, `_note` on the body (a scalar `inertia` under `x_legacy_link`, which also keeps `type` and `outboard_ref`), bushings on joints of any type, `outboard_bushing`, an upright's tensor when its body already existed, and the quoted wheel rate and preload in `x_converted_from_wheel_rate`. All shipped examples were re-migrated from their pre-0.100 sources this way (the hand edits since are kept); the MX-5 template keeps its refitted hinge lines, and each front wishbone's second pickup is placed on its line at the original pickup spacing (joint `_est: true`, since the fit stored only one point and the axis) |
| Viewer v4.7 | `svj_viewer_v4.6.html` → `svj_viewer_v4.7.html`. Opens `*.svj-combination.json` files and vehicles with `attachments[]` (assembled in the browser from the unit files dropped with them, same rules as `tools/assemble.py`); **Collision proxies** layer (sphere / box / cylinder wireframes that follow their bodies, red where overlapping in the pose, listed in the Poses panel); the link topology of a unified suspension is read from the joints, not inferred from `system_type`; generated (`x_derived`) bodies drawn faint; the built-in demo is the current MX-5 template (unified suspension) |
| Viewer v4.6 | `svj_viewer_v4.4.html` → `svj_viewer_v4.6.html`. **Poses panel** (joint sliders, named poses, per-pose CG, inertia and element lengths, animated bound meshes, save as pose) and a **unified-suspension reader**: a file with `wheel_stations[]` is shown through a corner-shaped view derived from its bodies, joints and elements (hardpoints from the carrier's markers, links from the joints on the carrier, springs, dampers, anti-roll bars, wheel, tyre and brake data); the view is read-only and never written back, the Suspension panel says so. Generated (`x_derived`) joints are folded away in the Poses panel; the mass-envelope warning ignores generated and attachment bodies and uses the axle span. Composite files from `tools/assemble.py` open and pose like any file (qualified ids); the viewer does not assemble `attachments[]` itself yet |
| Tooling | `element_angles()` in the constraint checker: the twist of torsional springs and dampers (torsion bars, anti-roll bar halves) in a pose. The validator no longer adds the unsprung summary to the body mass sum of a unified file |
| Tooling | `check_combination` compares interface `max_load.vertical_N` with the static weight beyond the connection (units without own wheels) |
| Spec / schema **v0.102** | **Collision proxies** (new §28). Additive. `collision[]` (sphere, box, cylinder; `position`, `orientation`, `margin`, `source_node`) on `chassis` and on `mass_bodies`; top-level `collision_ignore`; `_metadata.version` gains `0.102` |
| Spec / schema | v0.102 additions to §27: interface `supply` / `demand` (flow, pressure, power, torque, …) checked across a connection; supply-line roles `hydraulic_coupler`, `air_line_coupler`, `electrical_connector` |
| Tooling | `tools/migrate_suspension.py` accepts `-o file` (it wrote a file named `-o`) |
| Templates | `mazda_mx5_nd2_2024`: suspension hardpoints refitted so that the kinematics match reference characteristics (front caster 7.9°, kingpin inclination 14.4°, scrub 49 mm, roll centre 84 mm, camber and toe change with travel); the original points moved by 3–89 mm. The rear is now a true five-link (five rods; the two control arms were hinged, which over-constrained it and kept it from moving). The declared alignment equals the geometry (static camber −0.7° / −1.0° as declared) |
| Spec | §9.2.3.2 inference table: a MacPherson / Chapman strut's inboard joint is `spherical` (the top mount pivots), no longer `fixed`; a fixed top left the upright no motion under wheel travel, so strut stations did not close in the loop solver. `infer_joint_types`, the migration, the viewer and the nine shipped examples with struts (`fixed_strut_*_inboard` → `ball_strut_*_inboard`) follow |
| Tooling | `tools/anti_roll_bar.py` / `svj.antirollbar`: the physical anti-roll bar (two bar halves, drop links, torsional spring) from the bar's geometry and section; bar rate G J / L (spec 25.5) |
| Tooling | `tools/collision_check.py` / `svj.collision`: separation of proxy pairs of relatively movable bodies per pose, validator warnings and errors, `Vehicle.clashes()`; the assembler carries the units' proxies with qualified ids |
| Tooling | `tools/torsion_beam.py` / `svj.torsionbeam`: twist-beam axle as trailing arms plus a beam joint with a bushing soft in torsion (spec 25.11); the loop solver leaves bushing directions with a rate below `SOFT_RATE` (1e4) free |
| Tooling | `tools/leaf_pack.py`: `shackle` ends (link with two pins) and inter-leaf friction (`hysteresis_force`, Coulomb friction on the hinges) added |
| Tooling | `tools/leaf_pack.py` / `svj.leafpack`: flexible leaf pack as a chain of segments with torsional springs (spec 25.10); seat rate 48EI/L³ exact for any segment count |
| Spec / schema **v0.101** | **Attachments and combinations** (new §27; `proposals/svj_articulated_parts_proposal.md`, phase 4). Additive. **`interfaces[]`** (id, role, gender, body, marker / frame, size, max_load) with a role mating table (road trailers, agriculture, earthmoving and handling, military and construction, generic); **`attachments[]`** (units fitted to a vehicle); the **`*.svj-combination.json`** file with its own schema (`units`, `connections` carrying a joint object, `poses`). `vehicle_info.vehicle_class` gains `attachment`, whose `chassis` needs only `mass_total` and `center_of_gravity`. `.` in ids is reserved for qualified ids (`unit.id`). `_metadata.version` gains `0.101` |
| Tooling | New `tools/assemble.py` (mirror `svj-py/svj/assemble.py`): `check_interfaces()`, `mates()`, `check_combination()`, `assemble()`; CLI writes the composite. The composite's mass, CG and inertia are those of the combination; units are placed so interface frames coincide. `tools/validate.py` checks interfaces, `attachments[]` and combination files (the assembled composite is checked too); `x_assembled` documents may contain qualified ids. svj-py: `Vehicle.interfaces`, `.attachments`, `.assemble()`; `validate()` reports interface findings. 150 tests pass |
| Examples | `skeleton_6x4_camelback_tractor` and `skeleton_3axle_air_semi_trailer` declare a `fifth_wheel` / `kingpin` interface (0.101) and `examples/attachments/tractor_semi_trailer.svj-combination.json` joins them (spherical joint, `turning_left` pose); an attached unit's `wheel_stations` enter the composite as `unit.A1L` (schema station id pattern allows the prefix). New `examples/attachments/`: `tractor_host`, `front_loader` (an attachment unit) and the two ways of joining them (`tractor_loader.svj-combination.json`, `tractor_with_loader.svj.json`). The composite reproduces the CG and inertia of `skeleton_tractor_loader_hitch` in every pose |
| Spec / schema **v0.100** | **Unified suspension** (new §25; §9 deprecated; `proposals/svj_unified_suspension_proposal.md`). *Breaking*, with one release of transition. A suspension is bodies, joints and elements (§24) plus `wheel_stations[]` (`wheel_body`, `upright_body`, `wheel_center_marker`, `steering_joint`, `coupling_ref`, `topology_hint`, `wheel`, `tire`, `brake`, `alignment`, …) and `anti_roll_bars[]`. New `damper` constraint; `spring` and `damper` gain `kind` (`linear` / `torsional`) and `reference` (`element` / `wheel`); spring `spring_type`, `mass`, hydraulic / hydropneumatic springs without `rate`; `free_angle`; `visual`. Rack as a body on a lateral slide, leaf pack as a body with eye / slipper / seat joints, bump and rebound stops as spring elements. `mass_bodies` gain `name`, `inertia_orientation`, category `attachment` and `x_derived` (mass 0 allowed only on generated bodies). `chassis.markers`, `chassis.mass_bodies_complete`. `placement: link_between_points` works on link bodies (§22.6). The `suspension` section is deprecated: accepted, validators warn. `_metadata.version` gains `0.100` |
| Tooling | New `tools/migrate_suspension.py` (and mirror `svj-py/svj/migrate_suspension.py`): `migrate()`, `estimate_motion_ratio()`; generated items are `x_derived`. `tools/constraints_check.py` (and mirror): station, damper and torsional rules, lenient checks for derived items, `canonical_part_id` incl. `leaf_spring`. `tools/multiaxle_check.py` and `svj-py` read unified files (`Vehicle.is_unified`, `.wheel_stations`). `tools/integrity_check.py`: bodies held by joints at both ends may use `link_between_points`. `tools/validate.py` warns on `suspension` and accepts `0.100`. Tests: 133 pass; the three former corner-based files are kept as `svj-py/tests/fixtures/legacy_*.svj.json` |
| Tooling | New `tools/loop_solver.py` (and mirror `svj-py/svj/loopsolver.py`, spec §26): numerical loop-closure solver; `solve()`, `sweep()`, `gains()`, `alignment()`, `steering_axis()` (caster, kingpin inclination, scrub radius, caster trail), `check_alignment()` (declared `alignment` against the geometry); CLI sweeps. SAE J670 axes (z down). `Vehicle.solve_pose()`, `.wheel_sweep()`, `.suspension_gains()`. No format change |
| Examples | All 28 shipped files with a `suspension` section and the MX-5 template are migrated to the unified model in place; 25 of 29 validated without warnings at migration; the other three (the 8x8 swing-axle backbone truck, the Tatra T815-7 and the pendulum-axle modular trailer) lacked the pivot joints the old data never stated and now have them (swing half axles hinge on the chassis about the longitudinal axis, one pendulum pin per axle line), so all 29 validate without warnings. The viewer shows the migrated suspension from v4.6 |
| Spec / schema **v0.99.8** | **Contact** (§24.6.3; `proposals/svj_articulated_parts_proposal.md`, phase 5). Additive, so a patch. **`contact`** constraint between any two bodies (a hinged part and its parent included): `shape_a` / `shape_b` primitives on the frames — `point`, `plane` (infinite half-space, free side +Z), `sphere`, `box`, `cylinder` — and `law` `{gap, stiffness, damping, friction, restitution}` (`gap` is the signed reference-pose distance, `friction` a dimensionless coefficient). The contact law lives in `law` because `friction` and `damping` already mean joint torque and force on the other constraint types. Supported pairs: point / sphere / box / cylinder with a plane, sphere with sphere, point or sphere with a box. Contact with the ground or soil is out of scope. The part-name vocabulary (§24.2, `docs/naming_convention.md`) now includes the suspension, steering and brake parts (upright, wishbones, links, tie rod, rack, arb, …) with the multi-axle station suffix (`_a2l`). `_metadata.version` gains `0.99.8` |
| Tooling | `tools/constraints_check.py` (and mirror): `contact_distance()` (signed distance for every supported pair, in any pose), `contact_pair_supported()`; rules for shapes and dimensions, `law.stiffness`, reference-pose distance equal to `law.gap` (1 mm) and interpenetration warnings in poses. Derived (`x_derived`) bodies and joints are exempt from the mass, parent, loop and inertia rules. New `tools/suspension_view.py` (and mirror `svj-py/svj/suspension_view.py`, with a sync test): `expand_suspension()` / `with_expanded_suspension()` turn an authored suspension into bodies and `joint` constraints with coincident frames (existing `body_ref` bodies reused, shared axle bodies created once, notes for what the data does not state); checked clean on the BMW, MX-5, truck, Tatra and other examples. `tools/validate.py` accepts `0.99.8` |
| Examples | `skeleton_ff_articulated_panels`: `hatch` is called `tailgate` throughout, and four rubber-stop contacts (hood and tailgate, left and right) are added; it declares 0.99.8 |
| Proposals | `proposals/svj_unified_suspension_proposal.md`: the suspension as bodies, joints and elements, with the decisions taken (old section deprecated for one release, bodies stay in `chassis.mass_bodies`, motion ratio estimated and flagged in the migration, leaf springs as spring plus end joints, loop solver next, well-known parts keep their canonical names) |
| Spec / schema **v0.99.7** | **Part names** (§24.2; `docs/naming_convention.md`). Optional display **`name`** on `mass_bodies`, `constraints` and `poses` (`id` stays the key). A recommended **vocabulary for movable parts and attachments** — 22 canonical parts (door, hood, trunk, tailgate, fuel/charge flap, mirror, wiper, sunroof, cab, tipper body, loader boom and bucket, excavator boom/stick/bucket/swing frame, hitch lift arm / lower link / top link / drawbar, implement) with aliases, a side suffix rule (`_fl _fr _rl _rr`, `_l _r`; prefixes and `lf`/`lb` forms normalise), id patterns for joints (`hinge_<part>`, `slide_`, `ball_`, `fixed_`), cylinders (`<part>_cylinder`), struts, latches (`_latch`, `_check`), couplings (`_link`) and poses, and marker names (`hinge`, `<part>_hinge`, `<element>_base` / `_rod` / `_end`). `_metadata.version` gains `0.99.7` |
| Tooling | `tools/constraints_check.py` (and mirror): `canonical_part_id()`, `PART_CANONICAL`, `PART_ALIASES`; advisory warnings for a body id that is an *alias* of a listed part and for actuators named `_ram` / `_piston` (unlisted names are never flagged). `tools/validate.py` accepts `0.99.7` |
| Examples | The three movable-part examples follow the vocabulary and declare 0.99.7: ids renamed (`hatch` → `tailgate`; joints `hinge_<part>`; cylinders `<part>_cylinder`; latches `<part>_latch`; markers `hinge` / `<part>_hinge` / `<element>_base` / `_rod`) and bodies carry display names. Docs and snippets use the new ids |
| Spec / schema **v0.99.6** | **Constraint set completed** (§24.6.1, §24.6.2, §24.4; `proposals/svj_articulated_parts_proposal.md`, phase 3). Additive, so a patch. **`latch`**: `joint_ref`, `coordinate`, `position`, `holding_force`, `state` (a latch that is `latched` at the reference pose must engage at 0; several latches per joint allowed, e.g. lock + door check). **`coupling`**: `joint_a`/`joint_b` (+ `coordinate_a`/`_b`), `ratio`, `q_b = ratio · q_a`; coordinates a pose does not name are derived in either direction and propagate through chains. **`joint.drive`**: `{mode: free\|position\|velocity\|force, target, max_force, max_rate, stiffness, damping}` on one-coordinate joints. `constraints` entries need `id` and `type` only; `body_a`/`body_b` and markers/frames are required per type (joint, spring, actuator). **§7.2.2: `mass_bodies` may be a partial decomposition** — Σ bodies + Σ unsprung may not exceed `mass_total`, equality is checked only when the new `chassis.mass_bodies_complete` is `true`; the svj-py consistency warning follows this (it used to demand equality, which a list of movable parts alone can never meet). `_metadata.version` gains `0.99.6` |
| Tooling | `tools/constraints_check.py` (and its `svj-py` mirror): new rules for latch (joint and coordinate exist, position in range, latched-at-reference engages at 0), coupling (existing different coordinates, non-zero ratio, pose values satisfy it, derived coordinates in range, range-mapping and double-driven warnings) and drive (one-coordinate joint, target present and in range, `max_force` advisory); `apply_couplings()` and coupling-aware `pose_values()` so transforms, CG, inertia and element lengths all follow the linkage. `tools/validate.py` accepts version `0.99.6` |
| Examples | New `examples/skeleton_dump_truck_tipper_cab.svj.json` (tilting cab and tipper body on rams with locks, tailgate coupled to the body, four poses; inertia is a marked estimate). `skeleton_ff_articulated_panels` gains door latches, door-check detents, hood and hatch latches and a powered hatch drive and now declares 0.99.6 |
| Spec / schema **v0.99.5** | **Movable parts and attachments** (new §24; `proposals/svj_articulated_parts_proposal.md`, phase 1). Additive, so a patch — every earlier file still validates. Top-level **`constraints[]`** between `mass_bodies`, `chassis` and `ground`, joined by markers or inline frames (joint axis = +Z of the frame; the two frames coincide at the reference pose): **`joint`** (revolute, translational, cylindrical, spherical, universal, planar, fixed, with vector coordinates, `range`, `stop`, `friction`, `damping`, `bushing`), **`spring`** (`rate` / `rate_curve`, `free_length`, `preload`, `damping`), **`actuator`** (`retracted_length`, `stroke`, `bore_diameter` / `rod_diameter` / `max_pressure` or `max_force`). **`poses[]`** (joint coordinates, optional `aero_setting_ref`). **`chassis.markers`**. `mass_body.inertia` may be the full symmetric 3×3 matrix as well as the object, plus **`inertia_orientation`** (principal-axes frame); `mass_body` category `attachment`; body ids must not contain `.` (reserved for qualified ids of attached units). Derived per pose: rigid-body transforms, composite CG, composite inertia (parallel-axis, rotated tensors) and element lengths. `_metadata.version` gains `0.99.5` |
| Tooling | New `tools/constraints_check.py` (run by `tools/validate.py`; mirrored as `svj-py/svj/constraints.py` with a sync test): reference, range, frame-coincidence, connectivity (no floating bodies), closed-loop, inertia-symmetry and -plausibility checks, actuator reach in the reference pose and every pose; `--poses` prints CG, inertia and element lengths per pose. Functions `body_transforms`, `element_lengths`, `pose_cg`, `pose_inertia` (object or matrix), `body_inertia`, `actuator_force_limits`. `svj-py`: `Vehicle.constraints`, `.poses`, `.body_transforms()`, `.element_lengths()`, `.pose_cg()`, `.pose_inertia()`, `.body_inertia()`; `validate()` reports the findings as warnings. `tools/validate.py` accepts version `0.99.5` |
| Examples | `examples/skeleton_ff_articulated_panels.svj.json` — two doors, hood and hatch as hinged bodies with gas struts and five poses; `examples/skeleton_tractor_loader_hitch.svj.json` — tractor with front loader (boom, bucket, three cylinders whose strokes come from sweeping the joint ranges), rear hitch and implement, composite mass / CG / inertia including the attachments, six poses. Geometry and masses are illustrative |
| Spec / schema **v0.99.4** | **Strut and damper conventions**, from converter feedback. Additive, so a patch. **Strut:** §9.2.1 gave `strut_top` as both ends of the MacPherson/Chapman strut link (and §9.2.2.1 contradicted it by placing it "on upright side"), so a strut written as specified had zero length; the link's `outboard_ref` is now `hardpoints.strut_lower`, the lower clamp on the upright, added to §9.2.2.1 and to the minimum hardpoints, with `strut_top` the body-side end and the spring/damper mounts defined as `strut_top` / `strut_lower`. Old files stay schema-valid. **`damper.reference`** `"damper"` (default) or `"wheel"` (§9.4) with the conversion between the two and the rule that `motion_ratio` is absent or 1 for wheel-referenced curves; a wheel-referenced file read as damper-referenced scales the wheel force by about MR². **Mount names:** `inboard_point` / `outboard_point` documented as misspellings of `inboard_mount` / `outboard_mount`. `_metadata.version` gains `0.99.4` |
| Tooling | `tools/multibody_check.py` (and its `svj-py` mirror) gains three warnings: a link whose inboard point coincides with its outboard hardpoint (zero-length link; `pivot` links exempt; suggests `strut_lower` for struts), spring/damper `inboard_point` / `outboard_point`, and `damper.reference: "wheel"` with a `motion_ratio` other than 1. `tools/validate.py` accepts version `0.99.4`; viewer header shows SVJ v0.99.4 |
| Examples | The five MacPherson / Chapman-strut examples (`bmw_e30_325i_semi_trailing`, `corvette_c3_chapman_strut`, `skeleton_4wd_solid_axle`, `skeleton_ff_macpherson_torsion`, `skeleton_awd_ondemand_diff_control`) gain `strut_lower` and repoint the strut link to it (estimated on the strut axis through the lower ball joint at wheel-centre height); they all had zero-length struts before. All examples and the template declare `_metadata.version` 0.99.4 |
| Spec / schema **v0.99.3** | **Differential control** (§10.6.1, §10.8.1; from `proposals/svj_differential_control_proposal.md`). Additive, so a patch like v0.99.2 — every v0.96–v0.99.2 file still validates. **`lock_control`** on differentials and `transfer_case.center_diff`: a chain of stages (`input` → `curve` → `multiply`/`add`, optional `filter_time_constant` in seconds and `min`/`max` clamps) that modulates `lock`, `lock_power`, `lock_coast` or `preload`; an array of chains allows separate power and coast control. Inputs: `gear`, `brake`, `throttle`, `speed`, `rear_speed_ratio`, `oversteer_factor`, `slip_angle_front/rear`, plus `x_` custom names. **`transfer_case.coupling`** (`max_torque`, `ramp_torque`, `mechanism`) for torque-limited on-demand AWD couplings. `_metadata.version` gains `0.99.3` |
| Tooling | New `tools/drivetrain_check.py` (run by `tools/validate.py`, mirrored as `svj-py/svj/drivetrain.py` with a sync test): curve ordering, chain target overlap, `min` ≤ `max`, `ramp_torque` ≤ `max_torque`, lock control on open/locked/spool differentials, `on_demand` with neither `torque_split` nor `coupling`. `svj-py` `validate()` reports these as warnings. `tools/validate.py` accepts version `0.99.3` |
| Docs / examples | README gains a v0.99.3 section, the new examples in its tables, the cross-reference checkers in its tool and structure lists, and svj-py notes on the extra checks and `Vehicle.joints()`. All 25 examples and the template now declare `_metadata.version` 0.99.3 (only that line changed; each spec version is a superset of the last), so `validate.py` no longer prints a version advisory for them — every shipped file validates with no warnings, and all pass `integrity_check.py` |
| Examples | `examples/skeleton_awd_ondemand_diff_control.svj.json` — on-demand AWD skeleton using a clutch-pack coupling, a gear/brake/speed-ratio modulated centre lock and separate power and coast chains on the rear LSD (illustrative curves) |
| Spec / schema **v0.99.2** | **glTF visual binding layer, part 2** (§22). *Why a patch and not a minor bump:* every change is additive or a relaxation — the node pattern gains categories, `visual` appears at more places, and the new fields are optional with defaults that reproduce v0.97 behaviour, so every v0.96–v0.99.1 file (including all existing `SVJ::body::upright_fl` bindings) still validates. **Fixed the contradiction** between the schema pattern (`body\|helper\|lod`) and spec §22.5 (`body\|wheel\|suspension\|aero\|powertrain`), which made the spec's own examples fail validation: one category set now applies everywhere — `body`, `suspension`, `steering`, `wheel`, `brake`, `powertrain`, `aero`, `helper`, `lod`. **Coverage:** `visual` is now defined on suspension links, uprights and axle bodies, wheels and individual dual-wheel positions, springs, dampers, ARBs, brake discs and calipers, steering rack/column/wheel, engine/gearbox/clutch/transfer case, differentials, driveshafts and aero components (it existed only on the chassis, the corner and mass bodies). **`placement`:** `rigid` (default) or `link_between_points` for parts that are geometry between hardpoints, with `mesh_axis` (default `+x`), `from_point` (default: centroid of `inboard_points`) and `scale_to_length` (default `false`). **Naming:** id-suffix rule extended from uprights to every carrier, plus a canonical part-name vocabulary with aliases in `docs/naming_convention.md` (`upper_wishbone`, `tie_rod`, `panhard_rod`, `disc`, `rack`…), part first and corner last. `visual` now accepts `x_`/`_` keys (§20). `_metadata.version` gains `0.99.2` |
| Tooling | `tools/integrity_check.py` rewritten: walks every binding site (it previously looked at `chassis.mass_decomposition`, which no file uses, and guessed upright ids from the corner key), resolves the expected id per carrier, and adds the placement rules, the category advisory and the vocabulary advisory. A part shared by both stations of an axle (de Dion tube, torsion beam, beam axle) may now be bound from each station with the same node instead of being reported as a duplicate. `tools/validate.py` accepts version `0.99.2` |
| Examples | `examples/skeleton_visual_binding_dw_corner.svj.json` — double-wishbone skeleton with 45 bindings: upright, both wishbones, tie rod / toe link, spring, damper, brake disc and caliper, wheel on all four corners, plus steering rack, column and steering wheel, engine, gearbox, differential, body shell and a front splitter. Mesh files are placeholder paths; no third-party content |
| Tooling | New `tools/multibody_check.py` (run by `tools/validate.py`, mirrored as `svj-py/svj/multibody.py` with a sync test; `svj-py` `validate()` reports it as warnings) for the v0.96 multibody fields: unique mass-body ids, `parent` resolves and is acyclic, `body_ref` resolves and is claimed once, `outboard_ref` names an upright hardpoint, bushing count, unit quaternions, mass/CG mismatch between a part and its body, over-constrained spherical-inboard arms. All shipped examples and the template pass. `infer_joint_types()` / `effective_joints()` implement the proposal's inference table once, extended to `trailing_arm`, `semi_trailing_arm`, `torsion_beam`, `parallelogram`, `torque_rod`, `pivot`; new `Vehicle.joints()` in svj-py. Spec §9.2.3.2–9.2.3.3 now document `joint_type`, `inboard_joint_type`, `body_ref`, marker-form points and the inference rules (the v0.96 fields previously appeared only in the version history) |
| Viewer v4.4 | `svj_viewer_v4.3.html` → `svj_viewer_v4.4.html`. **Per-part mesh fitting.** New **Meshes** tab with a node tree per loaded glTF; clicking a mesh in 3D now selects the glTF node under the cursor (nearest `SVJ::…` node, else the node itself; ▲ Parent climbs, *whole asset* keeps the old behaviour). Edit a part with the gizmo, typed local position/rotation/scale, or arrow-key nudging in SAE axes (PgUp/PgDn = Z, Alt rotates, Shift ×10, step 0.1–100 mm); **Snap to** an SVJ point (any hardpoint, spring/damper mount, CG) by bounding-box centre or node origin; hide / isolate a part. Every edit is one Ctrl+Z step (drag or nudge burst) and counts in the save bar. **Save SVJ + GLB** (also Ctrl+S when meshes changed) downloads the corrected SVJ and one GLB per changed file: the GLB is not re-exported — only the glTF JSON chunk is patched (changed nodes' translation/rotation/scale, `matrix` replaced), the BIN chunk and every other byte stay identical (checked on real files with 59 and 140 nodes, `matrix` nodes and a mirrored root, and by reloading the saved GLB). A whole-asset offset is baked into the scene-root nodes and its `x_transform` removed from the SVJ; renamed files update `assets.meshes[].uri` and keep the folder part and separator style. Meshes are now parsed from the original buffer so the file can be rewritten. Fixes: the toolbar ✕ button did nothing (its handler was not global); a gizmo drag no longer logs one change per mouse event; the gizmo stays attached after the scene is rebuilt |
| Viewer v4.3 (multibody) | **Fix:** a file whose hardpoints or spring/damper mounts use the v0.96 marker form `{position, orientation}` made `loadData` throw (`coord.map is not a function`), so the viewer kept showing the previous vehicle; marker objects are now flattened on load and re-wrapped on Save, so orientations survive editing and export. Suspension tab lists the *effective* joint type of every link (inferred values marked `*`, not inferable `?`) with HTML-escaped names; the 3D view draws RGB orientation frames at oriented markers |
| Viewer v4.3 | `svj_viewer_v4.2.html` → `svj_viewer_v4.3.html`. Powertrain tab shows the v0.99.3 differential control: transfer-case type, split and `coupling` (mechanism, ramp and max torque), the centre differential, and every `lock_control` chain (target, ordered stages with input, multiply/add, filter time constant, clamps and a small curve sketch). Field values from the file are HTML-escaped. Rows for fields a file does not define are no longer printed as `undefined`. Header shows SVJ v0.99.3 |
| Viewer v4.2 | `svj_viewer_v4.1.html` → `svj_viewer_v4.2.html`. New **Performance** tab: straight-line full-throttle model (engine `torque_curve` or `electric.motors`, gearbox ratios and shift time, final drive, transfer-case range, hub reduction, torque-converter multiplication for automatics, traction limit μ × driven-axle load with longitudinal transfer and aero lift, drag, rolling resistance, grade, wheel/engine inertia). Charts: speed vs time with gear changes, engine rpm vs speed (per-gear lines + simulated sawtooth), tractive force per gear vs road load; hover readouts. KPIs 0–100 / 0–50 (trucks) / 0–200, 400 m, top speed (drag- or rev-limited), gradeability, power-to-weight, compared with `benchmarks` (`accel_0_100kph`, `top_speed`, `max_speed`, `geared_road_speed`, gradeability). Controls: load (kerb / kerb + driver / GVM), transfer range, μ, grade, shift and launch rpm. Inputs table tags each value as from the file or a default. Old speed/rpm charts removed from Powertrain (they used FL tyre radius only and stopped early); Powertrain final drive now skips inter-axle diffs |
| Viewer v4.1 | `svj_viewer_v4.0.html` → `svj_viewer_v4.1.html`. 3D: axle beams and drive housings, schematic frame rails (central backbone for swing-axle vehicles), axle labels, "Lift axles raised" toggle, dashed pneumatic/hydraulic circuit links, camera kept on edits. Overview: top-view axle layout (spacings in mm, axle groups, CG, steered/driven/liftable/duals; click a wheel to open it) and an axle & wheel editor — add axle at rear (copies the rearmost axle, extends its group and air circuit), remove axle (renumbers A{n}, refs, groups, couplings, steering), edit X and track (moves the whole station), steered/driven/liftable, single/dual and dual spacing; wheelbase recomputed per `wheelbase_reference`, `wheel_formula` recomputed; FL/FR/RL/RR converted to A-form on first structural edit; undo restores the whole document. Suspension: Station & Axle section (group, steering role, couplings, axle body, lift, duals); tyre width/aspect from `tires.sets`. Multi-axle quick checks in the validation box |
| Proposals | `proposals/trailer_coupling_research.md` — trailer coupling points and articulated combinations: OpenSCENARIO, a node-beam game, a truck simulator, UN R55 classes and D/Dc/V/S/U, ISO coupling standards; draft `coupling_points`, combination file and validation rules (not yet in spec/schema) |

---

## v0.99.1 — Real-Vehicle Data Patch

| Area | Change |
|---|---|
| Schema / spec | `axle_groups` (§23.2.1); `chassis.plated_masses`; `wheelbase_reference` values `bogie_centres`, `first_rear_axle`, `theoretical`, `explicit` + `wheelbase_from`/`wheelbase_to` (§23.6); `gearbox.type` `amt`; version `0.99.1` |
| Checker | Group ids/refs, axle in two groups, kerb-load sum vs mass_total, wheelbase vs declared definition; default front/rear groups split at the largest axle gap |
| svj-py | `axle_groups`, `plated_masses`; `weight_distribution_front` uses group kerb loads or front/rear group centres (was wrong on multi-axle vehicles); CLI lists groups; tests |
| Viewer | Axle groups panel; F/R bias correct for multi-axle vehicles |
| Examples | `man_tgs_32_430_8x4_twin_steer_tipper.svj.json` — first real multi-axle vehicle, from MAN's UK body-builder chassis sheet; `man_tgs_36_430_8x4_4_tridem_lift_tag.svj.json` — air-sprung tridem with steered lift tag axle; `oshkosh_hemtt_a4_m977a4_8x8.svj.json` — 8x8 with bogie-centre wheelbase and axle spreads measured from the product-sheet drawing; `tatra_t815_7_8x8_swing_axle.svj.json` — swing half-axles on a backbone tube, from Tatra's T815-7N0R99 data sheet |

---

## v0.99 — Multi-Axle Vehicles

### Summary

SVJ can now describe trucks, trailers and special vehicles with any number of axles, multiple wheels per hub, several steered axles and inter-axle load sharing. Fully backward-compatible: every v0.96–v0.98 file validates unchanged.

### New in this release

| Area | Change |
|---|---|
| Naming | `A{n}{L\|R\|C}` wheel stations; `FL/FR/RL/RR` kept as two-axle aliases (§23.1) |
| `axles` | Per-axle position, track, steered, driven, lift axle data (§23.2) |
| Steering | `steering.axle_ref`, `steering.additional_axles` (§8.6) |
| Wheels | `wheel.multiplicity`, `dual_spacing`, `positions` for dual wheels (§23.4) |
| `suspension_couplings` | `equalizer_rocker`, `walking_beam`, `trunnion_spring`, `pneumatic_circuit`, `hydraulic_circuit`, `custom` (§23.5) |
| Suspension types | `swing_axle`, `parallelogram`, `pendulum_axle`; `trailing_arm` may locate a beam axle |
| Springs / dampers | `rubber_torsion`, `rubber_block`, `hydropneumatic`, `hydraulic`, `none`; leaf end type & friction; `hydropneumatic` block; damper `hydraulic_strut`, `none` |
| Axle body / links | `portal_drop`, `hub_reduction_ratio`, `pendulum_pivot`/`pendulum_axis`/`roll_limit`; link types `torque_rod`, `pivot` |
| Other | `vehicle_info.wheel_formula`, `vehicle_class`, `drive_type: none`; `chassis.wheelbase_reference`; differential `axle_ref`, `inter_axle`, `through_drive`; `layout: multi_axle`; truck tyre size codes (`315/80R22.5`, `ST235/80R16`, `14.00R20`) |
| Tools | New `tools/multiaxle_check.py` (run by `validate.py` and `validate_override.py`); `integrity_check.py` handles any station name |
| svj-py 0.2.0 | Station-aware `Vehicle` (`stations`, alias-aware `corner()`, `axles`, `axle_count`, `wheel_count`, `tyre_count`, `wheel_formula`, `suspension_couplings`); validator runs the multi-axle rules and checks tire refs on every station and dual-wheel position; CLI `info` lists axles and couplings; trailers exempt from the CG-ahead-of-front-axle check; new tests |
| Viewer v4.0 | `svj_viewer_v3.9.html` → `svj_viewer_v4.0.html`: any number of stations with generated colours, dual wheels, coupling pivots/beams, axles and couplings panels, camera and grid fitted to vehicle length, number-key station highlight for up to 9 stations |
| Schema fixes | Truck tyre `size_code`s; `_` metadata keys allowed in pacejka coefficient groups; `$id`/description updated to v0.99; override schema accepts version `0.99` |
| Data | Mazda template tyre `source` corrected to the schema value `fitted` (detail kept in `_source_detail`) — the template now validates |
| Examples | 10 multi-axle skeletons (see README) |

### Compatibility

- `suspension`, `mass_unsprung_per_corner` and `half_shafts` accept any valid station name instead of exactly FL/FR/RL/RR. Files that mix naming forms, or use only some legacy names, are rejected by the cross-reference check.
- `spring.rate` is no longer required for `none`, `hydraulic`, `hydropneumatic`; damper curves are not required for `none`, `hydraulic_strut`.

---

## v0.98 — Validation, Benchmarks & Override Files

- `validation` block (§20a), `benchmarks` array (§20b), override files `*.svj-override.json` with RFC 7396 merge patch (§3.4), `tools/validate_override.py`.

---

## the game → SVJ Converter  v0.9.1  (tools/game_converter/)

### Summary

Converter v0.9.1 targets SVJ v0.97. All physics output is fully backward-compatible with v0.96. This release consolidates six months of improvements across the game mesh mesh pipeline, tire model, and physics parsers.

### New in this release

**Ephemeral-mesh transparency** (`game_mesh_reader.py`)
Blur-rim discs (`RIM_BLUR_*`, `rim blur lf/rf/lr/rr`) and damage panels (`damage`, `dent`, `bent`, `crash`, `deform`) are now rendered fully transparent in the exported GLB (`baseColorFactor=[0,0,0,0]`, `alphaMode=BLEND`). Previously these meshes were visible at rest, making every car look crashed or spinning.

**Bimodal alpha detection** (`game_mesh_reader.py`)
Materials with `blend_mode=1` are now classified as `MASK` (alpha cutout) or `BLEND` (true transparency) by inspecting the diffuse texture: if ≥85 % of alpha pixels are near-0 or near-255, the surface is a hard-edge cutout and gets `MASK`/`alphaCutoff=0.5`. Fixes grilles, belts, and licence-plate meshes that previously rendered as semi-transparent blobs.

**Front-axle Z alignment** (`game_mesh_reader.py`)
The GLB exporter now locates the front-axle hub nodes (`HUB_LF`/`HUB_RF`) in the game mesh node tree, derives their world-space Z coordinate, and inserts a root wrapper node with `translation=[0, 0, front_axle_z]`. This aligns the mesh so the front axle sits at Three.js Z = 0, matching the SVJ physics skeleton without any manual offset.

**Multi-LOD GLB export** (`game_mesh_reader.py`, `converter.py`)
`find_car_kn5_lods()` discovers all LOD game mesh files (`<stem>_LOD_B/C/D.game_mesh`) alongside the primary LOD A. `game_mesh_all_lods_to_glbs()` exports one GLB per LOD. The SVJ `assets.meshes` array lists all LODs with `"lod"` labels. Batch and single-car modes both include LOD GLBs in their ZIP output.

**Pacejka MF 6.2 block** (`tire_lab.py`, `converter.py`)
The virtual bench now fits and emits both MF 5.2 and MF 6.2 Pacejka blocks per tire set. MF 6.2 extends MF 5.2 with: camber vertical shift (`pVy3 = −CAMBER_GAIN`), full pressure-term placeholders (`pPy*`, `pPx*`), and representative combined-slip coefficients (`rBx`, `rBy`, `rCx`, `rCy`, etc.). The SVJ schema-standard key `pacejka` now carries the MF 6.2 block; the MF 5.2 block is retained at `pacejka_mf52` for simulators that only support the older format.

**MF 6.2 plots** (`tire_lab.py`)
Two new diagnostic plots: (1) `mf62_lateral_png` — the game vs MF 6.2 overlay at all Fz / camber levels with a camber-split residual cloud; (2) `mf62_camber_png` — camber sensitivity and thrust comparison at three load levels, demonstrating that `pVy3` correctly captures the game's linear camber thrust. Both are rendered in the Tire Lab tab.

**`data_origin` provenance block** (`converter.py`)
`_metadata.data_origin` is now always emitted (`type:"simulation"`, `detail` from `open_car` source note, `confidence:"medium"` for unpacked `data/`, `"low"` otherwise). Satisfies SVJ 0.95 §1.

**Encrypted-car detection** (`acd_reader.py`, `converter.py`, batch)
When a car ships with only `data.acd` (no unpacked `data/`), the loader returns an empty ini map with a clear "needs unpack" note instead of silently producing an empty SVJ. Single-car and batch modes surface a user-readable Content Manager unpack workflow. Batch writes `skipped.txt` listing all encrypted cars.

**Batch-only UI** (`converter.py`)
The Gradio interface is now one tab (batch conversion) plus one tab (Tire Lab). The former per-file upload tab was removed to keep the workflow focused: use batch for folders, Tire Lab for single-tyre inspection.

**Degenerate-axle NaN guard** (`tire_lab.py`, `converter.py`)
When a tyre section yields a degenerate sweep (all Fy or Fx values identical — e.g. truck axles with zero lateral stiffness), the R² is reported as `NaN` rather than crashing. `_clean()` in `converter.py` converts all non-finite floats to `null` so the JSON output is always strict-spec compliant.

### Changed Files

| File | Change |
|------|--------|
| `tools/game_converter/game_mesh_reader.py` | Ephemeral transparency; bimodal alpha; front-axle alignment; multi-LOD export |
| `tools/game_converter/tire_lab.py` | MF 6.2 block + plots; NaN guard; `build_svj_pacejka_blocks()` dual-output API |
| `tools/game_converter/converter.py` | MF 6.2 wired in; data_origin; batch-only UI; LOD GLBs in ZIP; NaN clean |
| `tools/game_converter/ac_parsers.py` | Full engine/drivetrain/brakes/aero/suspension/electronics/setup parsers |
| `tools/game_converter/acd_reader.py` | Encrypted-car detection and clear user guidance |

---

## v0.97 — glTF Visual Binding Layer

### Summary

v0.97 adds an optional glTF visual binding system on top of the existing physics data format. The physics schema is fully backward-compatible — all v0.96 files are valid v0.97 files without any changes.

### New Features

**Flexible coordinate system declaration** (`_metadata.coordinate_system`)  
The field now accepts either a named standard string (`"SAE_J670"`, `"ISO_8855"`, `"OpenDRIVE"`) or a custom axis-specification object:
```json
"coordinate_system": { "up": "Y", "forward": "-Z", "handedness": "right" }
```
This allows glTF assets (which default to Y-up, -Z-forward in Blender/DCC tools) to be described without ambiguity alongside the SAE physics data.

**Flexible units declaration** (`_metadata.units`)  
Now accepts `"SI"` (unchanged default), `"meters"`, or `"millimeters"`. Useful when interoperating with glTF pipelines that work in millimeters.

**Asset manifest** (`assets.meshes`)  
New optional top-level block listing the glTF mesh files a vehicle uses:
```json
"assets": {
  "meshes": [
    { "id": "chassis_body", "uri": "meshes/car.glb" }
  ]
}
```
Each entry has a stable `id` (referenced from `visual.mesh_ref`) and a relative URI.

**Visual binding** (`visual` property on body objects)  
Chassis, mass-decomposition bodies, and suspension uprights now accept a `visual` object that binds them to a specific glTF node using the `SVJ::category::name` naming convention:
```json
"visual": {
  "mesh_ref": "chassis_body",
  "node": "SVJ::body::chassis"
}
```
See `docs/naming_convention.md` for the full convention specification.

**`tools/integrity_check.py`**  
New CLI tool that validates all visual bindings in an SVJ file: pattern compliance, id-suffix matching, mesh_ref validity, and node uniqueness. Exits non-zero on errors; use `--strict` to also fail on warnings.

### Changed Files

| File | Change |
|------|--------|
| `schema/svj.schema.json` | Patched `_metadata.coordinate_system` and `_metadata.units`; added `assets` property and `visual_binding` definition; added `visual` to `chassis`, `mass_body`, and `suspension_corner` |
| `examples/formula_f1_2025_aero.svj.json` | Updated to v0.97 — adds `assets` block and `visual` bindings on chassis, uprights, and aero components |
| `docs/naming_convention.md` | New |
| `tools/integrity_check.py` | New |

### Backward Compatibility

All `_metadata.version: "0.96"` files validate against the v0.97 schema without changes. The new fields (`assets`, `visual`) are optional throughout.

To opt into the new version string, change `_metadata.version` from `"0.96"` to `"0.97"`.

---

## v0.96

Initial public release. See `README.md` for the full feature list.
