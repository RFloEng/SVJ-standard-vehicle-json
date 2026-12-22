# SVJ v0.120 audit: errors in the standard and suggested changes (2026-12-22)

Baseline: commit `760f990`. Three independent reviews (physics and conventions; spec against schema and validators; logic and ambiguity), then a check of the main findings. Nothing in the standard, the schema or the code was changed. Line numbers are of `spec/SVJ_Spec.md` unless a file is named.

**Marks.** ✔ = reproduced or re-read for this report (command run, or the quoted text checked). ○ = from a review, not re-checked. "likely" = a judgement, not a proof.

**Status.** Steps A and B of the proposed order are done in v0.120.1: findings 1–4, 6–10, 12, the example data, and the spec-text list except the "SAE" label of finding 5 and the `pad.mu` lookup in `referencecheck.py`. v0.121 settles 15–26 and v0.122 settles 5, 11, 13 and 14. v0.122.1 settles the validator and schema list of P3; the spec-text list was done in v0.120.1 and the `pad.mu` lookup after v0.122.1. No finding of this audit is open. Found while fixing: `loop_solver.py examples/formula_f1_2025_aero.svj.json --station RL` does not close away from zero travel (it did not before either).

## P1. Wrong results or broken workflows

| # | Finding | Where | Suggested change | Mark |
|---|---|---|---|---|
| 1 | The §18.1 conversion recipe produces the old SAE frame (Y right, Z down). Followed literally it gives a mirrored, upside-down car labelled ISO. | 1993–2008 | `svj_x = src_z; svj_y = -src_x; svj_z = src_y`, fix the table, and say that the source frame is left-handed (rotations need `P·R·Pᵀ`). | ✔ |
| 2 | Script input `steering_angle` is "positive to the left"; §8.5 says positive steers right. A stability controller would act the wrong way. | 3567 vs 430 | "positive steers right (§8.5)". | ✔ |
| 3 | "An output the script does not return is zero, the neutral value". For `throttle_limit` and `rev_limit` zero means closed throttle and a 0 rpm limit. | 3556, 3579, 3582 | A "neutral" column: `throttle_limit` 1, `rev_limit` none, `clutch_request` none; define the polarity of `clutch_request`. | ✔ |
| 4 | An MF 5.2 tyre set has no `pKy4`; missing coefficients read as 0, so cornering stiffness is 0. The spec's own "minimum" set gives Fx but **Fy = 0**. | 1078, 1260, 1307; `tiremodel.py` | For `MF52`, `pKy4` is 2 when absent; add `pKy2` to the minimum set; warn when Kyα = 0. | ✔ |
| 5 | The spec calls property-file (Pacejka/TYDEX) signs "SAE_J670". The MF-Tyre manual (p. 26) states ISO axes with `tan α = Vsy/Vx`: the slip angle is opposite to SVJ's, but Y is not flipped. Imported asymmetry and camber thrust come out mirrored. | 1239; `frame.py`, `tiremodel.py` | A third `axis_system` (for example `MF_TYRE`) with its own conversion, keeping `SAE_J670` for true Y-right sets. Add a sign test with ply steer and camber. | ✔ convention; ○ numbers |
| 6 | Anti-roll-bar and twist-beam generators put the `_l` parts on the right side. | `antirollbar.py:55`, `torsionbeam.py:22` | Left = +y; test that `_l` bodies have y > 0. | ✔ |
| 7 | The leaf-pack generator returns a **negative** spring rate with ISO coordinates (front x greater than rear x), and arch and shackle still assume Z down. The test hides it by placing the front behind the rear. | `leafpack.py:34–62` | Use `abs()`, flip arch and shackle, reject front ≤ rear, fix the test. | ✔ |
| 8 | `convert_frame` leaves `hardpoints`, `links[].inboard_points` and spring mounts of legacy files unconverted but relabels the file ISO. | `frame.py` `VECTOR_KEYS` | Convert them, or refuse and ask for migration first. | ✔ |
| 9 | Brush model: `Cα = c·a²·w/3` is six times too small. With `c` in N/m³ and `a` half the contact length it is `2·c·a²·w`. | 1184 | Correct the formula. | ✔ |
| 10 | Validator traceback on schema-valid files: a mistyped `wheel_center_marker`; `wheel.multiplicity: "2"` (more cases reported). The whole report is lost. | `steeringcheck.py:95`, `multiaxle.py:135` | Guard types; run each checker isolated so that one crash is reported and the rest still print. Add mutation fuzzing to CI. | ✔ |
| 11 | `wheel_stations[].wheel`, `tire`, `brake`, `alignment` are bare objects in the schema: `rim_diameter: -5`, `camber: "x"`, `disc: "garbage"` and an unknown `set_ref` give no schema error. | schema, `wheel_station` | Move the legacy property blocks to shared definitions and reference them; unknown `set_ref` is an error. | ✔ |
| 12 | `tools/validate.py` rejects valid modular (`$ref`) files; `svj validate` accepts them. | `tools/validate.py`, `validate_override.py` | Resolve references with the loader first. | ✔ |
| 13 | §13.4 aero maps (arrays, `yaw_rad`) and the schema (objects) are different formats; the MX-5 template uses **degrees**. A spec-conforming file is rejected. | 1613–1629; schema `aero_map` | One format, radians, documented extrapolation; convert the template. | ✔ |
| 14 | Aero components: spec requires `id`, schema requires `name`. | 1637; schema 2177 | Use the existing `aero_component` definition; `id` is the key. | ✔ |

## P2. Two correct readers would build different cars

| # | Question the standard does not settle | Suggestion | Mark |
|---|---|---|---|
| 15 | Motor `gear_ratio` and `final_drive` together: the EV example has 9.0 in both (81:1 or 9:1). | Wheel torque = motor torque × `gear_ratio` × `final_drive`; fix the example. | ✔ example |
| 16 | Hub reduction exists only in an `x_` key after migration, and readers must ignore `x_`. The portal-axle 6x6 loses its 1.95 reduction. | Add `hub_reduction_ratio` to the station or half-shaft. | ✔ |
| 17 | Changing the ABS/TC `active_level` does not say whether the level's slip window replaces the top-level one. | The active level wins; default 0, written in the spec. | ✔ text |
| 18 | Declared alignment against geometry: "precedence documented" (history), no rule in the text. | Geometry wins; a setup value rotates the wheel by the difference. | ○ |
| 19 | Anti-roll bars: no lever length, `wheel_rate_equiv` undefined (factor 2), the MX-5 adjuster changes only `bar_rate`, and a generated bar can be counted twice. | `lever_length`, a definition, and a `modelled_by` list. | ○ |
| 20 | Controllers: how two cuts combine, whether outputs are held, whether the declarative aid also runs. | Zero-order hold; max of cuts; a running script replaces its `fallback` block. | ○ |
| 21 | In a combination, a trailer's `tire.set_ref` is not qualified and can resolve to the tractor's set. | Qualify and copy tyre sets; say what happens to anti-roll bars. | ○ (reproduced by the review) |
| 22 | §21 says minor versions are additive, but 0.100 is breaking, 0.109 flips the axes, and the closed version list rejects any newer file. | Version pattern plus warning; `min_reader_version`; state how versions compare. | ✔ enum |
| 23 | Aero maps: no ride-height reference point, no rule when two maps give `Cd`, several signs and reference lengths missing. | `reference.ride_height_points`; multiply ratios; define signs in ISO. | ○ |
| 24 | LSD: `T_lock` does not say whether it is the difference between the output torques or the torque moved across (a factor of 2). (A negative output is not itself an error: a locked or heavily locking differential can brake one wheel.) | Define it as the left/right **difference** the lock can hold, with equal speeds while it holds. | ○ likely |
| 25 | Mass: the `mass_bodies_complete` rule in the §7 table counts unsprung mass twice for current files. | Say "legacy files only" in the table and in m₀. | ○ |
| 26 | Smaller precedence gaps: torsional spring with `reference: wheel` (N/m or Nm/rad); no global table interpolation rule; slip ratio and its radius undefined; order between tyre models; default inflation pressure; regen torque reference point; wheel spin inertia in three places; `suspension` with `wheel_stations` together. | One precedence table and one table rule in §2. | ○ |

## P3. Tooling and text

**Validators and schema** (✔ unless marked):
- `NaN`, unknown keys such as `chasis` or `mass_totl`, and `units: "millimeters"` all pass with a plain OK.
- A file with `axles[]` and a differential but no stations gets a false `axle_ref not present`.
- ○ `svj validate` skips the collision, camera and script checks; `x_` keys are rejected in several objects; `rate_curve` alone is refused in coupling springs; `center_diff` does not share the differential schema; asset `uri` rules are not enforced; reserved body ids `chassis` and `ground` are accepted; a false "unsprung" warning appears when spring ids do not start with `spring_`.

**Spec text** (○ unless marked):
- ✔ The wheel table still requires `tire_section_width` and `tire_aspect_ratio`, which the schema does not have (4290–4291).
- Examples still in SAE signs (2368, 2660–2662); "principal axes" at 252 against products of inertia; `pad.mu` does not exist (1521); wrong cross-references (1818, 2253).
- The alignment rule names the wrong side for sign flipping in ISO (4251); the inertia chain (907) omits clutch, gearbox input and propshaft; the temperature formula (1885) applies the total heat to each component's own resistance.
- Bushing "typical values" (4142) are far below what §24.4 allows, probably N/mm labelled N/m.
- Chassis stiffness in Nm/deg and N/mm although the format says SI (341–342).
- Wording of scrub radius, camber/toe and wheel recession (3034, 3116–3117).

**Code** (○): the SAE→ISO tyre rewrite misses `ssz1/3/4` and `qBz10`; the spec says `My` changes sign and the code, correctly, does not.

## Shipped examples (✔)

- `formula_f1_2025_aero`: `wheelbase` 3.6 m, rear wheel centres at x = −2.8; `track_rear` 1.55, markers give 1.60.
- `bmw_e30_325i_semi_trailing`: `loaded_radius` 0.295, wheel centres at z = 0.33: the tyres float 35 mm.
- `skeleton_visual_binding_dw_corner`: `loaded_radius` 0.313, centres at z = 0.30: 13 mm into the ground.

A validator check of wheel-centre height against `loaded_radius`, and of `wheelbase` and track against the centres, would catch all three.

## Suggestions, in order of value

1. **A table of sign tests** (steering, yaw, slip angle, camber, Fy, Mz, camber, toe, left/right) that every reader and generator must reproduce. It covers findings 1, 2, 5, 6, 7 and 8.
2. **Make the spec executable:** validate every JSON block of the spec against the schema in CI, and compare its field tables with the schema.
3. **One precedence table** for every quantity with two representations, and one rule for tables (interpolation and ends).
4. **One check list** shared by `validate.py` and `svj validate`, with crash isolation and mutation fuzzing.
5. **Name every default** in one place; "no hidden defaults" is not true today.
6. Move the definitions that are still live out of Annex A before it is removed.

## Proposed order of work

| Step | Findings | Version impact |
|---|---|---|
| A. Code bugs | 6, 7, 8, 10, 12, example data | none |
| B. Sign and formula errors in the text | 1, 2, 3, 4, 9, spec text | patch |
| C. Schema tightening | 11, 13, 14 | minor; may reject files accepted today |
| D. Semantics | 5, 15–26 | minor; each needs a decision |

## Not checked

The Magic Formula equations against the published paper (only missing-coefficient behaviour and the manual's axis convention); USD and mesh tooling; the viewer; the Chrono converter beyond signs; ISO 8855 and SAE J670 texts; the real-world correctness of example data. Validator fuzzing was a sample, so more crash sites may exist.
