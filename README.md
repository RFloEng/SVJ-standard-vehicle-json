<p align="center">
  <img src="docs/logoSVJ.png" alt="SVJ — Standard Vehicle JSON" width="200"/>
</p>

# SVJ — Standard Vehicle JSON

**One file that says what a car is, so every simulator can read it.**

[![CI](https://github.com/RFloEng/SVJ-standard-vehicle-json/actions/workflows/ci.yml/badge.svg)](https://github.com/RFloEng/SVJ-standard-vehicle-json/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)

Every vehicle simulator has its own way of describing a car: a game reads its own text files, a node-beam simulator wants meshes, a multibody package wants templates full of bushing matrices, a vehicle-dynamics package has its own parameter format. Moving one car between two of them means writing one-off scripts, guessing units, and losing data at every step.

SVJ is the common ground. It is a plain, human-readable JSON format that can describe a whole vehicle in engineering terms, from a 1077 kg MX-5 with its double-wishbone front axle and limited-slip differential, down to the stiffness of a single bushing or the Pacejka coefficients of a tyre. A converter then takes from the file what its target understands. A game may use 40 fields, a multibody tool nearly all of them, and each one ignores the rest.

> **SVJ is not a simulator and not a physics engine.** It is a vocabulary: a precise way to write down what a car *is*, so that any tool can read it. The numbers live in the JSON; 3D models (glTF, OpenUSD) only give the shapes and colours.

---

## A first look

A file can be tiny. This one is valid, and enough to share a car's basic dimensions and its engine:

```json
{
  "_metadata": { "specification": "SVJ", "version": "0.122.1", "coordinate_system": "ISO_8855", "units": "SI" },
  "chassis": {
    "mass_total": 1077,
    "center_of_gravity": [-1.086, 0.0, 0.43],
    "wheelbase": 2.31,
    "track_front": 1.50,
    "track_rear": 1.51
  },
  "powertrain": {
    "engine": { "torque_curve": [[1000, 110], [3000, 195], [4500, 203], [6500, 150]] }
  }
}
```

Everything is optional, so you add only what you know. A complete file, like [`templates/mazda_mx5_nd2_2024.svj.json`](templates/mazda_mx5_nd2_2024.svj.json), describes a vehicle ready for multibody dynamics. Values you only estimated carry an `_est` flag, so nobody mistakes a guess for a measurement.

Units are SI. The vehicle frame is ISO 8855: **X forward, Y left, Z up**.

---

## Who is it for?

| You are… | SVJ gives you… |
|---|---|
| **A simulator developer** | A well-specified input format, a validator, and converters to read from instead of inventing your own |
| **A vehicle modeller or engineer** | One place for geometry, masses, suspension, tyres and powertrain, with provenance on every estimate |
| **A tool author** | A schema, a Python library and a set of checks to build on |
| **A modder or a data collector** | A readable format that you can open in a text editor and diff in Git |

---

## Try it in five minutes

You need Python 3.10 or later.

**1. Install and check a file**

```bash
git clone https://github.com/RFloEng/SVJ-standard-vehicle-json.git
cd SVJ-standard-vehicle-json
pip install jsonschema
python tools/validate.py templates/mazda_mx5_nd2_2024.svj.json
```

You get `OK  Valid SVJ 0.122.1`, plus warnings that say, in plain words, what looks physically off (a spring that pulls at rest, an inertia that is not physical, a brake bias that the hardware does not give).

**2. See it in 3D.** Open [`viewer/svj_viewer_v5.0.html`](viewer/svj_viewer_v5.0.html) in a browser (it loads three.js from a CDN, so it needs a network connection) and drag a `.svj.json` file onto it. You can orbit the car, inspect the suspension and drivetrain, look through the driver's eyes, and line up a 3D model with the physics data ([guide](docs/viewer_mesh_fitting.md)).

**3. Ask the numbers a question**

```bash
# How does this tyre behave? Cornering stiffness, peak grip, pneumatic trail...
python tools/tire_model.py templates/mazda_mx5_nd2_2024.svj.json

# How do camber and toe change when the front-left wheel moves over a bump?
python tools/loop_solver.py templates/mazda_mx5_nd2_2024.svj.json --station FL

# Where are the doors and the hood when open, and what happens to the centre of gravity?
python tools/constraints_check.py --poses examples/skeleton_tractor_loader_hitch.svj.json
```

**4. Use it from Python**

```bash
pip install ./svj-py
```

```python
import svj

car = svj.load("templates/mazda_mx5_nd2_2024.svj.json")
print(car.mass_total)                 # 1077.0
print(car.topologies())               # {'FL': 'double_wishbone', ...}
print(car.get("powertrain.engine.max_power"))
print(svj.__version__, svj.SPEC_VERSION)   # the library version, and the spec version it implements
```

The library has its own version number (`svj.__version__`), separate from the spec version (`svj.SPEC_VERSION`).

---

## What a file can describe

Think of it as layers. Use the ones you need.

| Layer | What it covers |
|---|---|
| **Chassis** | Mass, centre of gravity, full inertia tensors, a split into rigid bodies (engine, fuel, driver…), torsional stiffness |
| **Suspension** | Bodies, joints, springs, dampers and anti-roll bars for any layout: double wishbone, MacPherson, multi-link, torsion beam, solid axle, De Dion, swing axle…, with bushings from rigid to full 6-DOF |
| **Steering** | Rack geometry, ratios, power assist, steering wheel placement, extra steered axles |
| **Tyres** | Pacejka MF 5.2 / 6.2, TMeasy, brush model, references to FTire, CDTire, MF-Swift, and **Lua scripts** for models the Magic Formula cannot replicate |
| **Brakes** | The whole chain from pedal to caliper, discs with thermal properties, ABS and stability control with selectable levels, hand brake |
| **Drivetrain** | Engine (with boost, part-load torque, engine braking), clutch, gearbox, transfer case, differentials with state-dependent lock, half-shafts |
| **Aerodynamics** | Coefficients and maps by ride height, yaw and speed, wing components, active systems |
| **Electric and hybrid** | Motors from P0 to in-wheel, battery pack, inverters, regeneration |
| **Many axles** | Trucks, trailers and special vehicles: any number of axles, dual wheels, lift axles, walking beams and air circuits |
| **Movable parts** | Doors, hood, tilt cabs, loaders, hitches and attached units, as joints, springs and actuators with named poses |
| **Driver and aids** | Throttle and brake feel, traction control, launch control, pedal and steering limits, and Lua controllers |
| **Views** | Camera positions: the driver's eyes, hood, bumper, chase |
| **Setups and variants** | What can be adjusted and within what limits; named setups; alternative engines or parts |
| **Look** | glTF and OpenUSD bindings that tie each part to a 3D node, for shapes and colours only |

The full reference is the [specification](spec/SVJ_Spec.md).

### Behaviour that is logic, not a number

Most things in SVJ are plain data. For the few that are logic, such as a stability controller or an unusual tyre model, a file may carry a short **Lua script** next to its declarative description. Scripts are optional and sandboxed, always come with a declarative fallback, and carry test cases so that any implementation can prove it gives the same results. The Magic Formula stays the standard tyre model. See [spec §32](spec/SVJ_Spec.md) and the examples [`controller_traction_control`](examples/controller_traction_control.svj.json) and [`tire_script_example`](examples/tire_script_example.svj.json).

---

## Design principles

- **The JSON is the authority.** Physics lives in the file. 3D models are for how the car looks.
- **Explicit over implicit.** Every value is stated; no hidden defaults.
- **Everything optional, nothing lost.** Use what you have. Simulators ignore what they cannot use.
- **Multi-fidelity.** Three levels of bushing compliance, four tyre models, scripts when a table is not enough.
- **Honest data.** Estimates are marked, and the validator checks that the numbers agree with each other.
- **Human-readable and diff-able.** SI units, meaningful names, no binary blobs.
- **Extensible.** Simulator-specific data goes under `x_` keys that everyone else ignores.

---

## Tools

Every tool is a Python script in [`tools/`](tools/); the code lives in [`svj-py`](svj-py/). `tools/validate.py` runs most of the checkers for you, so start there.

**Check a file**

| Tool | What it does |
|---|---|
| `tools/validate.py` | The main entry point: schema validation plus every cross-reference and physical-consistency check below. Takes one or more files; exits non-zero on errors. |
| `tools/reference_check.py` | Physical consistency of the reference pose, springs, mass and inertia, brakes, bushings, aero and driver aids (spec §7.4, §12.6, §13.3, §24.4, §24.5) |
| `tools/multiaxle_check.py` | Multi-axle references: naming, contiguous axles, couplings, dual wheels (§23.7) |
| `tools/multibody_check.py` | Multibody references, unit quaternions, mass and CG consistency; `--joints` prints the effective joint types (§9.2.3) |
| `tools/constraints_check.py` | Movable parts: references, ranges, connectivity, actuator reach in every pose; `--poses` prints CG, inertia and element lengths (§24) |
| `tools/collision_check.py` | Clearance between collision proxies, pose by pose (§28) |
| `tools/drivetrain_check.py` | Differential lock control and on-demand couplings (§10.6.1, §10.8.1) |
| `tools/engine_check.py` | Engine declaration: firing order, aspiration, boost, limiter, and the sound sources a game should simulate (§10.3.2, §14.2) |
| `tools/powertrain_check.py` | Part-load torque, shift points, torque converter and clutch capacity (§10.3.6, §10.4, §10.5.2) |
| `tools/steering_check.py` | Steering ratios, wheel placement and linkage against rack travel (§8.7) |
| `tools/camera_check.py` | Camera positions, including the driver's eyes against the steering wheel (§31) |
| `tools/script_check.py` | Lua scripts: signals, file hashes, forbidden libraries, compilation and conformance steps; needs `pip install lupa` to run them (§32) |
| `tools/setup_check.py` | Adjustments and setups: ranges, allowed values, `apply_setup` (§29) |
| `tools/variant_check.py` | Variants; `--apply ID` produces a standalone file (§29.5) |
| `tools/integrity_check.py` | glTF visual bindings: node names, ids, categories, placement rules; `--strict` also fails on warnings |
| `tools/mesh_check.py` | Opens the glTF / OpenUSD assets and checks that bound nodes exist and sit where the SVJ part says (§22.9) |

**Compute something from the data**

| Tool | What it does |
|---|---|
| `tools/tire_model.py` | Magic Formula evaluator: Fx, Fy, Mz, My for any load, slip, camber and pressure (§11.13) |
| `tools/loop_solver.py` | Wheel travel sweeps with camber, toe, bump steer and camber gain; `--check-alignment` and `--check-motion-ratio` compare declared values with the geometry (§26) |
| `tools/assemble.py` | Fits attached units (loader, trailer…) to a vehicle and builds one composite document (§27) |

**Build parts from a few numbers**

| Tool | What it does |
|---|---|
| `tools/anti_roll_bar.py` | Anti-roll bar halves, drop links and torsional spring from the bar's geometry and section (§25.5) |
| `tools/torsion_beam.py` | Twist-beam axle: trailing arms and a beam that is soft in torsion (§25.11) |
| `tools/leaf_pack.py` | Flexible leaf pack: segment bodies, hinges and torsional springs (§25.10) |

**Convert and migrate**

| Tool | What it does |
|---|---|
| `tools/chrono_convert.py` | SVJ ↔ Project Chrono::Vehicle JSON, with a report of what is exact, converted, assumed or lost (§30) |
| `tools/convert_frame.py` | SAE J670 ↔ ISO 8855, detects the frame a file is written in (§2.1) |
| `tools/upgrade.py` | Brings an older file up to the current spec version (dry run unless `--write`) |
| `tools/migrate_suspension.py` | Old corner-based suspension to the unified bodies-and-joints model (§25.8) |
| `tools/suspension_view.py` | Expands an authored suspension into bodies and joints (a transition tool) |
| `tools/validate_override.py` | Resolves an `*.svj-override.json` (base + patch) and validates the result |
| `tools/gltf2usd.py`, `tools/usd2gltf.py` | glTF ↔ OpenUSD for SVJ assets (need the optional `usd-core`) (§22.10) |
| `tools/spec_toc.py` | Regenerates the table of contents of the spec |

---

## Examples

Every example validates against the current schema. A few to start with:

| File | What it shows |
|---|---|
| [`templates/mazda_mx5_nd2_2024.svj.json`](templates/mazda_mx5_nd2_2024.svj.json) | A complete road car: double wishbones, multi-link rear, limited-slip differential, cameras |
| [`examples/tire_mf62_245_40r18.svj.json`](examples/tire_mf62_245_40r18.svj.json) | A standalone Pacejka MF 6.2 tyre file |
| [`examples/controller_traction_control.svj.json`](examples/controller_traction_control.svj.json) | A Lua traction-control controller with its declarative fallback and test cases |
| [`examples/tire_script_example.svj.json`](examples/tire_script_example.svj.json) | A tyre modelled by a Lua script, with a Magic Formula approximation |
| [`examples/formula_f1_2025_aero.svj.json`](examples/formula_f1_2025_aero.svj.json) | Pushrod and pullrod suspension, a detailed aero model |
| [`examples/skeleton_dump_truck_tipper_cab.svj.json`](examples/skeleton_dump_truck_tipper_cab.svj.json) | Movable parts: tilting cab, tipper on rams, linked tailgate, poses |
| [`examples/skeleton_tractor_loader_hitch.svj.json`](examples/skeleton_tractor_loader_hitch.svj.json) | A tractor with a front loader and hitch; the composite CG includes the attachments |
| [`examples/man_tgs_32_430_8x4_twin_steer_tipper.svj.json`](examples/man_tgs_32_430_8x4_twin_steer_tipper.svj.json) | A real multi-axle truck, from the maker's published data |

<details>
<summary><b>All examples</b> — two-axle cars, multi-axle trucks and trailers, skeletons</summary>

**Cars and special cases**

| File | Layout | Front | Rear |
|---|---|---|---|
| `formula_f1_2025_aero.svj.json` | RWD | `double_wishbone` (pushrod) | `double_wishbone` (pullrod) |
| `alfa_romeo_75_de_dion.svj.json` | RWD | `double_wishbone` | `de_dion` with a Watt linkage |
| `bmw_e30_325i_semi_trailing.svj.json` | RWD | `macpherson` | `semi_trailing_arm` |
| `corvette_c3_chapman_strut.svj.json` | RWD | `double_wishbone` | `chapman_strut` |
| `citroen_2cv_trailing_arm.svj.json` | FWD | `trailing_arm` | `trailing_arm` |
| `skeleton_ff_macpherson_torsion.svj.json` | FWD | `macpherson` | `torsion_beam` |
| `skeleton_awd_ev_dual_motor.svj.json` | AWD | `double_wishbone` | `double_wishbone` |
| `skeleton_4wd_solid_axle.svj.json` | 4WD | `macpherson` | `solid_axle` |
| `skeleton_awd_ondemand_diff_control.svj.json` | AWD | `macpherson` | `solid_axle`; on-demand coupling and modulated differential lock |
| `skeleton_visual_binding_dw_corner.svj.json` | — | `double_wishbone` corner with 45 glTF bindings | — |
| `skeleton_ff_articulated_panels.svj.json` | FWD | `macpherson` | `torsion_beam`; doors, hood and power tailgate with latches and contacts |
| `skeleton_dump_truck_tipper_cab.svj.json` | 6x4 | leaf | walking-beam tandem; tilting cab, tipper, linked tailgate |
| `skeleton_tractor_loader_hitch.svj.json` | 4WD | `macpherson` | `solid_axle`; loader, hitch and implement |
| `tire_mf62_245_40r18.svj.json` | — | standalone Pacejka MF 6.2 tyre | — |
| `tire_script_example.svj.json` | — | a tyre modelled by a Lua script | — |
| `controller_traction_control.svj.json` | — | a Lua traction-control controller | — |

**Real multi-axle vehicles** (published manufacturer data plus marked estimates)

| File | Wheel formula | Suspension | Data used |
|---|---|---|---|
| `man_tgs_32_430_8x4_twin_steer_tipper.svj.json` | 8x4/4 | leaf solid axles | Axle spacings, group loads, tyres, powertrain, turning circle |
| `man_tgs_36_430_8x4_4_tridem_lift_tag.svj.json` | 8x4/4 | leaf steer axle, air-sprung tandem, steered lift tag axle | As above, plus the air circuit |
| `tatra_t815_7_8x8_swing_axle.svj.json` | 8x8/4 | `swing_axle` with air springs | Dimensions, masses, tyres, powertrain, performance |
| `oshkosh_hemtt_a4_m977a4_8x8.svj.json` | 8x8/4 | air-sprung beam axles | Wheelbase, track, masses, tyres, models (axle spreads are low confidence) |

**Multi-axle skeletons** (representative estimates, not production data)

| File | Wheel formula | Suspension | Special feature |
|---|---|---|---|
| `skeleton_6x4_walking_beam_dump_truck.svj.json` | 6x4 | `solid_axle` | `walking_beam`, duals, inter-axle diff |
| `skeleton_6x4_camelback_tractor.svj.json` | 6x4 | `solid_axle` | `trunnion_spring`, slipper-end friction |
| `skeleton_8x4_pusher_lift_axle_truck.svj.json` | 8x4/4 | `solid_axle`, `parallelogram` | self-steer lift axle, `pneumatic_circuit` |
| `skeleton_8x8_swing_axle_backbone_truck.svj.json` | 8x8/4 | `swing_axle` | twin steer, shared leaf `walking_beam` |
| `skeleton_6x6_portal_hydropneumatic.svj.json` | 6x6/2 | `solid_axle` (portal) | `hydropneumatic`, roll and pitch `hydraulic_circuit` |
| `skeleton_3axle_air_semi_trailer.svj.json` | — | `trailing_arm` + beam axle | lift axle, duals, `pneumatic_circuit` |
| `skeleton_tandem_leaf_trailer_equalizer.svj.json` | — | `solid_axle` (leaf) | `equalizer_rocker` |
| `skeleton_tandem_torsion_axle_trailer.svj.json` | — | `trailing_arm` | `rubber_torsion`, independent axles |
| `skeleton_4axle_modular_trailer_pendulum.svj.json` | — | `pendulum_axle` | 3-point `hydraulic_circuit`, 4 tyres per axle line |
| `skeleton_reverse_trike_center_wheel.svj.json` | 3x1 | `double_wishbone`, `trailing_arm` | centreline `A2C` station |

</details>

---

## What's new

The current schema version is **0.122.1**. Recent changes:

- **v0.122.1**: validators report `NaN`, misspelt keys and reserved ids; a few false errors removed
- **v0.122**: tyre property-file signs (`MF_TYRE`), checked wheel-station data, aero maps in radians
- **v0.121**: rules for every case where two readers could build different cars: precedence, how ratios and controller outputs combine, hub reduction
- **v0.120.1**: corrections to sign conventions, formulas, defaults and tools (no new fields)
- **v0.120**: clutch torque capacity, driver limits (pedal forces, steering wheel torque and rate)
- **v0.119**: Lua scripts for driver-aid controllers and for tyre models the Magic Formula cannot replicate
- **v0.118**: selectable levels for ABS and traction control
- **v0.117**: camera positions (driver's eyes, hood, chase), and a camera menu in the viewer
- **v0.116**: charger boost response and intercoolers
- **v0.115**: hand brake; **v0.114**: speed-sensitive differential lock; **v0.113**: tyre class and fitting surface

The full list is in [`CHANGELOG.md`](CHANGELOG.md); the details of the earliest releases are in [`docs/release_notes_v0.97-v0.102.md`](docs/release_notes_v0.97-v0.102.md). `tools/upgrade.py` brings an older file up to date.

---

## Repository layout

```
schema/        JSON Schema Draft-07 (v0.122.1) and the override-file schema
spec/          The specification (SVJ_Spec.md)
docs/          Naming convention for 3D nodes, viewer guide, early release notes
examples/      Cars, trucks, trailers, tyres, controllers (and examples/scripts/ for Lua files)
templates/     A complete vehicle to start from
tools/         Command-line tools (thin wrappers; the code is in svj-py)
svj-py/        Python library and command-line interface, with the test suite
viewer/        The 3D inspector and editor (one HTML file; drop an SVJ file on it)
proposals/     Design proposals and research notes
```

## Contributing

Questions, corrections and proposals are welcome as [issues](https://github.com/RFloEng/SVJ-standard-vehicle-json/issues). The tests run with `pip install -e "./svj-py[dev]"` and `python -m pytest svj-py`; CI runs them on Linux and Windows. Every spec change comes with a schema change, a checker where one makes sense, tests, and a line in the [changelog](CHANGELOG.md).

## License

Apache License 2.0 — see [LICENSE](LICENSE).
