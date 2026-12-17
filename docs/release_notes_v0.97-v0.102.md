# Release notes: v0.97 – v0.102

The detailed notes of the early releases, moved here from the README so that the README can stay a short introduction.
Everything after v0.102 is in [`CHANGELOG.md`](../CHANGELOG.md) and the [specification](../spec/SVJ_Spec.md).

---

## v0.102 — Collision proxies

A body or the chassis can carry **`collision[]`**: a few `sphere` / `box` / `cylinder` proxies in vehicle coordinates, with an optional `margin`. They answer "does the lid hit the cab in this pose?" without the visual mesh: pairs of bodies that can move relative to each other (not welded together, not joined directly by a hinge, not listed in `collision_ignore`) are compared in the reference pose and in every pose, and the validator warns about overlaps. `python tools/collision_check.py file.svj.json` lists the closest pairs per pose; `Vehicle.clashes(pose)` does the same from Python; an assembled combination carries its units' proxies with qualified ids. Details: [`spec/SVJ_Spec.md` §28](../spec/SVJ_Spec.md).

## v0.101 — Attachments and combinations

A loader, a mower, a tipper body, a crane or a semi-trailer is a **unit: an ordinary SVJ file** that declares **`interfaces[]`** (a frame, a role such as `loader_mount`, `three_point_lower_link`, `fifth_wheel` or `container_corner_casting`, a gender and sizes). Roles mate in pairs from a table in the standard, sizes must agree, and a connection is a joint, so a fitted unit moves, has mass and inertia and takes poses like any part. List the units in a vehicle's **`attachments[]`** or in a `*.svj-combination.json` file; **`python tools/assemble.py file -o composite.svj.json`** places the units so the interface frames coincide, qualifies their ids (`loader.loader_boom`) and builds one composite document (mass, CG, inertia) that validation, poses and the loop solver then work on. `examples/attachments/` splits the loader tractor into host + loader; the composite reproduces the single-file CG and inertia in every pose. The tractor and semi-trailer examples join at a fifth wheel (`tractor_semi_trailer.svj-combination.json`). Not yet: axles, tyres, brakes and power flow of attached units, capacity checks. Details: [`spec/SVJ_Spec.md` §27](../spec/SVJ_Spec.md).

## v0.100 — Unified suspension *(breaking, one release of transition)*

A suspension is no longer a typed corner: it is **bodies, joints and elements** (the §24 model) plus a thin `wheel_stations[]` list. The component defines the mechanism, never a type name: an upright, arms and a tie rod joined by the joints they have; a `spring` (linear or `kind: torsional`) and a `damper`; a rack on a slide; a leaf pack with eye, slipper and seat joints. `wheel_stations[]` names the roles an analysis needs (`wheel_body`, `upright_body`, `wheel_center_marker`, `steering_joint`) and keeps tyre, brake and reference alignment; `anti_roll_bars[]` holds bar data until its geometry exists. Data quoted at the wheel is written as `reference: "wheel"` elements; a wheel rate converts to an element rate through the motion ratio (given, or estimated from the geometry and flagged). Generated items carry `x_derived: true` and are checked leniently until refined. The `suspension` section is deprecated: still accepted, validators warn. **`python tools/migrate_suspension.py old.svj.json -o new.svj.json`** converts a file; all shipped examples and the template are migrated. Wheel travel, camber, toe and bump steer come from `tools/loop_solver.py` (spec §26). The viewer (v4.7) shows the unified suspension read-only, through a view derived from the bodies and joints (link topology from the real joints), opens combination files and vehicles with `attachments[]` by assembling them from the files dropped together, and draws the collision proxies, red where they overlap in the shown pose. Details: [`spec/SVJ_Spec.md` §25](../spec/SVJ_Spec.md), [`proposals/svj_unified_suspension_proposal.md`](../proposals/svj_unified_suspension_proposal.md).

## v0.99.8 — Contact

A **`contact`** constraint stops a part against a pad, seal or seat: primitive shapes (point, plane, sphere, box, cylinder) on markers and a penalty law (`gap`, `stiffness`, `damping`, `friction`, `restitution`), between any two bodies, including a hinged part and its parent. The checker computes the signed distance between the shapes at the reference pose and in every pose, so a hood that does not actually touch its rubber stops, or a pose that pushes a part through a stop, is reported. The panels example gains rubber stops under the hood and tailgate. The part-name vocabulary now also covers the suspension, steering and brake parts, so an upright keeps the name *upright*. `tools/suspension_view.py` expands an authored suspension into the same body / joint model (the first step of [`proposals/svj_unified_suspension_proposal.md`](../proposals/svj_unified_suspension_proposal.md), which makes the components define the mechanism).

---

## v0.99.7 — Part Names

Parts need names other people (and other tools) understand. Bodies, constraints and poses may now carry a short display **`name`** next to their stable `id`, and [`docs/naming_convention.md`](./naming_convention.md) gains a recommended **vocabulary for movable parts and attachments**: doors, hood, trunk, tailgate, flaps, mirrors, cab, tipper body, front loader, excavator parts, three-point hitch parts and implements, each with the aliases other tools use, side suffixes (`door_fl`, `mirror_r`), patterns for joint, cylinder, strut, latch and pose ids (`hinge_door_fl`, `loader_boom_cylinder`, `door_fl_latch`) and marker names (`hinge`, `<part>_hinge`, `<element>_base` / `_rod`). The checker flags an *alias* of a listed part (`hatch` for `tailgate`) and leaves unlisted names alone. The three movable-part examples follow it.

---

## v0.99.6 — Constraint Set Completed

The movable-parts model of v0.99.5 gains the rest of what a real assembly needs:

- **`latch`** — holds a joint at a position until a force releases it: door and hood latches, door-check detents, cab and tipper locks.
- **`coupling`** — `q_b = ratio · q_a`: a linkage that makes one joint follow another (self-opening tailgate, a parallel-lift loader keeping the bucket level, mirrored doors). A pose names one joint and the coupled one is derived.
- **`joint.drive`** — a motor or powered hinge on a one-coordinate joint (`position`, `velocity` or `force` mode, with torque / force and speed limits): a power liftgate, a slew drive.
- **Partial decompositions** — `mass_bodies` no longer has to cover the whole vehicle: listing only the movable parts and attachments is valid (the remainder is the rest of the vehicle); `chassis.mass_bodies_complete: true` asks for the exhaustive check.
- **`examples/skeleton_dump_truck_tipper_cab.svj.json`** — tilting cab on a ram with a lock, tipper body on a ram with a hook, tailgate opened by a linkage as the body tips (coupling), poses for transport, cab tilted, 30° and full tip with the per-pose CG and ram lengths.

---

## v0.99.5 — Movable Parts and Attachments

A vehicle can now carry **physical, articulated parts**: doors, hood, tilt cab, tipper body, and equipment such as a tractor's front loader or three-point hitch. A part is a `mass_body` (mass, CG, full inertia tensor, markers); `constraints[]` connect parts, and `poses[]` name configurations.

- **`joint`** — revolute, translational, cylindrical, spherical, universal, planar or fixed, with vector coordinates, ranges, end stops, friction, damping and optional bushing compliance. The joint axis is the +Z axis of its marker frame.
- **`spring`** — a passive force element (gas strut, return spring) between two markers.
- **`actuator`** — a linear drive with stroke and force limits (`bore_diameter` × `max_pressure`): the loader, tipper and lift cylinders.
- **Inertia** — `mass_body.inertia` may be the full symmetric 3×3 matrix as well as the Ixx/Iyy/Izz/products object, with an optional `inertia_orientation` for principal axes.
- **Poses** — for any pose a tool derives the body transforms, the composite **CG and inertia**, and the **length of every spring and actuator**, and checks each actuator can reach it.

```json
"constraints": [
  { "id": "hinge_loader_boom", "type": "joint", "joint_type": "revolute", "body_a": "chassis", "marker_a": "loader_boom_hinge",
    "body_b": "loader_boom", "marker_b": "hinge", "range": { "min": -0.15, "max": 0.95 } },
  { "id": "loader_boom_cylinder", "type": "actuator", "body_a": "chassis", "marker_a": "loader_boom_cylinder_base",
    "body_b": "loader_boom", "marker_b": "loader_boom_cylinder_rod", "retracted_length": 0.82, "stroke": { "min": 0, "max": 0.55 },
    "bore_diameter": 0.08, "rod_diameter": 0.045, "max_pressure": 18000000 }
],
"poses": [ { "id": "transport" }, { "id": "loader_dump", "values": { "hinge_loader_boom": 0.9, "hinge_loader_bucket": -0.8 } } ]
```

`python tools/constraints_check.py --poses examples/skeleton_tractor_loader_hitch.svj.json` prints the CG, inertia and element lengths of every pose. `tools/constraints_check.py` runs from `tools/validate.py` (the code is `svj.constraints` in `svj-py`, with `Vehicle.pose_cg()`, `pose_inertia()`, `element_lengths()`, `body_transforms()`). Contacts, latches, linked joints and attachments in their own files are planned; viewer animation of poses is the next step. Details: [`spec/SVJ_Spec.md` §24](../spec/SVJ_Spec.md), [`proposals/svj_articulated_parts_proposal.md`](../proposals/svj_articulated_parts_proposal.md).

---

## v0.99.4 — Strut and Damper Conventions

Three points raised by converter authors when they checked converted vehicles against the spec:

- **MacPherson / Chapman strut:** the spec gave `strut_top` as both ends of the strut link, so a strut written as specified had zero length and a solver could not locate the corner. The link now ends at the new **`strut_lower`** hardpoint, the strut's lower clamp on the upright; `strut_top` stays the body-side end. `tools/multibody_check.py` warns about any zero-length link, and the five shipped MacPherson/Chapman examples were corrected (their `strut_lower` values are estimates on the strut axis through the lower ball joint).
- **`damper.reference`** (`"damper"` default, or `"wheel"`): says where the force-velocity curves are defined. Simulators that work at the wheel can now state their values as wheel values instead of inventing a damper geometry; the spec gives the conversion (`v_damper = v_wheel × MR`, `F_damper = F_wheel ÷ MR`).
- **Mount names:** spring and damper use `inboard_mount` / `outboard_mount`. The `inboard_point` / `outboard_point` spellings some converters wrote were silently ignored; `validate.py` now warns.

All additive: older files stay schema-valid (the zero-length strut is a warning, not an error).

---

## v0.99.3 — Differential Control

Auditing a game → SVJ converter against 1,398 cars showed two AWD driveline features SVJ could not express. Both are additive and optional; every earlier file still validates.

- **`lock_control`** — a differential lock that is *modulated* by the driving state instead of being constant. A chain of stages, each reading an input (`gear`, `brake`, `throttle`, `speed`, `rear_speed_ratio`, `oversteer_factor`, `slip_angle_front/rear`), mapping it through a curve and combining it with `multiply` or `add`, with an optional filter time constant and clamps. Allowed on any differential and on `transfer_case.center_diff`; an array of chains gives separate power and coast control.
- **`transfer_case.coupling`** — a torque-limited centre coupling for on-demand AWD (`max_torque`, `ramp_torque`, `mechanism`).

```json
"transfer_case": {
  "type": "on_demand",
  "coupling": { "mechanism": "clutch_pack", "ramp_torque": 40.9, "max_torque": 816.6 },
  "center_diff": { "type": "lsd_clutch", "lock_power": 0.4, "lock_coast": 0.2,
    "lock_control": { "target": "lock", "stages": [
      { "input": "gear",  "combine": "multiply", "curve": [[1, 1.0], [2, 0.8], [3, 0.6]] },
      { "input": "brake", "combine": "multiply", "curve": [[0, 1], [1, 0]], "filter_time_constant": 0.1 }
    ] } }
}
```

Alongside it, tooling for the older v0.96 multibody fields (`joint_type`, `body_ref`, marker orientations) was completed:

- **`tools/drivetrain_check.py`** and **`tools/multibody_check.py`** run automatically from `tools/validate.py` (the code is in `svj-py`). The multibody checker verifies `body_ref` / `parent` / `outboard_ref` cross-references and unit quaternions, and defines one shared joint-type inference (spec §9.2.3.2) — `python tools/multibody_check.py --joints file.svj.json` prints every link's effective joints.
- **Viewer v4.3** shows the coupling, the centre differential and every lock chain in the Powertrain tab, shows effective joint types in the Suspension tab and draws orientation frames in 3D. It also fixes a crash on files that use the marker form `{position, orientation}` for hardpoints.
- **`examples/skeleton_awd_ondemand_diff_control.svj.json`** — a worked example. The control curves are illustrative.
- Every example and the template were brought up to the then-current `_metadata.version` (each version is a strict superset of the previous one, so no content changed).

Details: [`proposals/svj_differential_control_proposal.md`](../proposals/svj_differential_control_proposal.md), [`spec/SVJ_Spec.md` §10.6.1, §10.8.1](../spec/SVJ_Spec.md).

---

## v0.99.2 — Visual Binding Layer, Part 2

The glTF layer (§22) now reaches every mechanical part, and the schema and the spec agree on one category set:

- **One category list** — `body`, `suspension`, `steering`, `wheel`, `brake`, `powertrain`, `aero`, `helper`, `lod`. Before this patch the schema accepted only `body`/`helper`/`lod` while the spec text used `suspension`, `wheel` and `aero`, so the spec's own examples failed validation.
- **`visual` everywhere it is needed** — suspension links (wishbones, arms, tie rods), uprights, axle bodies, wheels and each wheel of a dual set, springs, dampers, ARBs, brake discs and calipers, steering rack/column/wheel, powertrain units, driveshafts and aero components.
- **`placement`** — a wishbone has no body frame, so `placement: "link_between_points"` places the mesh from the link's own hardpoints (`mesh_axis`, `from_point`, `scale_to_length`). The default `rigid` is exactly the v0.97 behaviour.
- **Canonical part names** — `docs/naming_convention.md` lists the recommended name for each common part and the aliases other tools use, so exporters converge: `SVJ::suspension::upper_wishbone_fl`, `SVJ::brake::disc_fl`, `SVJ::steering::wheel`.
- **`examples/skeleton_visual_binding_dw_corner.svj.json`** — a worked example with 45 bindings.

All additive: every earlier file, and every `SVJ::body::upright_fl` binding, still validates.

---

## v0.99.1 — Real-Vehicle Data Patch

Added while building the first real multi-axle example, because published truck data didn't fit v0.99:

- **`axle_groups`**: loads per axle group (design, legal and unladen), since makers publish "front axles 14 200 kg", not per-axle figures.
- **`chassis.plated_masses`**: gross vehicle and combination masses, design vs legal.
- **`wheelbase_reference`**: new values `bogie_centres`, `first_rear_axle`, `theoretical` and `explicit` (with `wheelbase_from` / `wheelbase_to`), because every maker measures "wheelbase" differently on multi-axle vehicles.
- **First real-vehicle multi-axle example:** `man_tgs_32_430_8x4_twin_steer_tipper.svj.json`, built from MAN's UK body-builder chassis sheet.

---

## v0.99 — Multi-Axle Vehicles

SVJ now describes trucks, trailers and special vehicles, not just four-corner cars. All additions are optional; existing `FL/FR/RL/RR` files are unchanged.

- **Station naming** `A{n}{L|R|C}` for any axle count; `FL/FR/RL/RR` stay valid as aliases for two-axle vehicles.
- **`axles`** — position, track, steered/driven, lift axles.
- **Multiple wheels per hub** — `wheel.multiplicity` + `positions` for duals.
- **Multi-axle steering** — `steering.additional_axles` (mechanical link, self-steer, command, hydraulic, active).
- **`suspension_couplings`** — walking beams, equalizer rockers, trunnion springs, air and hydraulic circuits.
- **New suspension types** `swing_axle`, `parallelogram`, `pendulum_axle`; new spring types `rubber_torsion`, `rubber_block`, `hydropneumatic`, `hydraulic`, `none`; portal axles; truck tyre size codes.

```json
"suspension": { "A1L": {…}, "A1R": {…}, "A2L": {…}, "A2R": {…}, "A3L": {…}, "A3R": {…} },
"axles": [ { "id": "A1", "steered": true }, { "id": "A2", "driven": true }, { "id": "A3", "driven": true } ],
"suspension_couplings": [
  { "id": "rear_bogie_L", "type": "walking_beam", "side": "L", "axle_refs": ["A2", "A3"], "pivot_position": [-4.52, -0.55, -0.63] }
]
```

`tools/validate.py` now also runs `tools/multiaxle_check.py`, which checks the cross-references a schema can't (naming form, contiguous axles, coupling and torque-rod references, dual-wheel positions). The Python library (`svj-py` 0.2.0) and the 3D viewer (v4.2) read any number of axles, dual wheels and couplings; the viewer also draws a top-view axle layout, axle beams and frame, and can add, remove and edit axles and dual wheels. Full details: [`spec/SVJ_Spec.md` §23](../spec/SVJ_Spec.md).

---

## v0.98 — Validation, Benchmarks & Override Files

Three additive, optional pieces of metadata/tooling:

- **`validation`** — records whether/how the assembled vehicle has been correlated against physical test data (`status`, `method`, `test_reference`, `correlation_quality`, ...). Field-level provenance already existed (`_est`, `_source`); this adds the same idea at the vehicle level.
- **`benchmarks`** — an array of KPI entries (`id`, `value`, `unit`, `type: target|measured|simulated`) so performance targets travel with the model instead of a side spreadsheet.
- **Override files** (`*.svj-override.json`) — a `base` + RFC 7396 JSON Merge Patch `patch`, for DOE variants and partial-disclosure supplier hand-offs without duplicating the whole vehicle. See [`spec/SVJ_Spec.md` §3.4](../spec/SVJ_Spec.md#34-override-files-v098).

```json
"validation": {
  "status": "correlated",
  "method": "physical_test",
  "correlation_quality": "good"
},
"benchmarks": [
  { "id": "skidpad_lateral_g", "value": 0.95, "unit": "g", "type": "target" }
]
```

```json
{
  "_metadata": { "specification": "SVJ-OVERRIDE", "version": "0.98", "base": "./mazda_mx5_nd2_2024.svj.json" },
  "patch": { "suspension": { "FL": { "spring": { "rate": 32000 } } } }
}
```

Validate an override file (resolves `base` + `patch`, then validates the result against the standard schema):

```bash
python tools/validate_override.py examples/bmw_e30_325i_quick_rack.svj-override.json
```

---

## v0.97 — glTF Visual Binding Layer

SVJ v0.97 adds an optional layer for connecting physics bodies to their 3D visual representations in glTF assets. This is designed for pipelines that use Blender, Maya, or other DCC tools alongside a simulation environment.

### Asset Manifest

Declare the glTF files your vehicle uses:

```json
"assets": {
  "meshes": [
    { "id": "chassis_body", "uri": "meshes/car_body.glb" },
    { "id": "wheel_set",    "uri": "meshes/wheels.glb" }
  ]
}
```

### Visual Binding

Attach a `visual` field to any body in the file:

```json
"chassis": {
  "mass_total": 1077,
  "visual": {
    "mesh_ref": "chassis_body",
    "node": "SVJ::body::chassis"
  }
}
```

Since v0.99.2 the same field also sits on suspension links, uprights, wheels, springs, dampers, brakes, steering parts, powertrain units and aero components, and a part defined by hardpoints says so:

```json
{
  "name": "lower_wishbone",
  "inboard_points": [[0.20, -0.26, -0.16], [-0.18, -0.26, -0.15]],
  "outboard_ref": "hardpoints.lower_ball_joint",
  "visual": {
    "mesh_ref": "suspension_set",
    "node": "SVJ::suspension::lower_wishbone_fl",
    "placement": "link_between_points",
    "mesh_axis": "+y"
  }
}
```

The `node` value must follow the **SVJ Naming Convention** — see [`docs/naming_convention.md`](./naming_convention.md) for the full specification, including the canonical part names.

### Flexible Coordinate System Declaration

The `_metadata.coordinate_system` field now accepts an explicit axis object for glTF compatibility (Blender default is Y-up, -Z-forward):

```json
"_metadata": {
  "coordinate_system": { "up": "Y", "forward": "-Z", "handedness": "right" },
  "units": "meters"
}
```

The physics data coordinate system (ISO_8855 by default from v0.109; legacy files declare SAE_J670) is separate from the glTF asset convention and both can be documented in the same file.

### Integrity Checker

Validate all visual bindings before committing:

```bash
python tools/integrity_check.py path/to/vehicle.svj.json
python tools/integrity_check.py path/to/vehicle.svj.json --strict
```
