# SVJ project review and improvement plan (2026-12-10)

Scope: spec v0.113, schema, `tools/`, `svj-py`, viewer v5.0, examples and template, docs. Baseline at review time: 511 tests pass, 2 skipped; `tools/validate.py` gives no error on any shipped vehicle file.

**Status (2026-12-17):** every item below is done except these: the viewer is not yet split into modules (item 11, "later"), `Mx` of the tyre model (item 12, S15), and the module-name clash with STJ's `validate` (item 12, S14). Items 1–10, S5, S13, S16 and the P3 tidiness items (pyflakes in CI, the Chrono inertia note, the package-version rule) are in the repository.

Findings are ordered by priority. **P1** is a bug that gives wrong results or breaks a promised workflow. **P2** is a gap that will mislead users or slow the project. **P3** is tidiness.

## P1: bugs

### 1. `svj.load()` reads and writes files in the system encoding, not UTF-8
- **Where:** `svj-py/svj/loader.py:37` and `:107` (including `$ref` files), `validator.py:49`, `vehicle.py:653` (`save`).
- **Effect:** on Windows (cp1252), 28 of 35 shipped files load with garbled text, for example `→` and `≠` in descriptions and notes. The numbers are unaffected. `Vehicle.save()` can raise `UnicodeEncodeError` on characters outside cp1252.
- **Fix:** add `encoding="utf-8"` to the four calls, plus a test that loads a file with non-ASCII text and compares it with `json.loads(bytes.decode("utf-8"))`.

### 2. `svj.load()` refuses files that `tools/validate.py` accepts
- **Where:** `svj-py/svj/validator.py` merges errors and warnings into one list, and `loader.load()` raises `SVJValidationError` when that list is not empty.
- **Effect:** 5 shipped examples cannot be loaded with default settings: three Chrono vehicles, `chrono_suv_patrol` and `skeleton_ff_recirculating_ball`. Their only findings are warnings, such as source inertias that fail the triangle inequality, or a parent/joint mismatch.
- **Fix:**
  - `validate()` returns `(errors, warnings)`, or findings that carry a severity.
  - `load()` raises on errors only and exposes the warnings as `vehicle.warnings`.
  - Keep a compatibility shim for the old list-returning call.
- This also closes simulator item S14: a callable validator that gives errors and warnings.

### 3. `svj.load()` skips all validation outside the repository layout
- **Where:** `loader._find_schema_near` looks for the schema only next to the file or in `../schema`, and the consistency checks run only when a schema was found.
- **Effect:** for a pip-installed package and a file anywhere else, `validate_on_load=True` silently validates nothing. The schema is not in the package (`pyproject.toml` has no package data).
- **Fix:**
  - Ship `svj.schema.json` inside the package and load it with `importlib.resources`.
  - Always run the consistency checks.
  - Test this from a temporary directory.

### 4. The override example is broken, and `validate.py` mis-handles override files
- `examples/bmw_e30_325i_stiffer_front.svj-override.json` patches `suspension.FL/FR`, which v0.100 removed (simulator item S16).
- `validate.py examples/*.json` validates the override file as if it were an SVJ document and reports 3 schema errors.
- **Fix:**
  - Rewrite the override against `constraints[...]`, or replace it with a variant (§29.5) and keep the override only as a format example.
  - `validate.py` detects `SVJ-OVERRIDE`, resolves it (as `validate_override.py` does) and validates the result.

## P2: gaps

### 5. The examples demonstrate old versions
- 27 of 35 files are v0.109, 2 are v0.110, 5 are v0.111 and 1 is v0.112.
- The v0.111 rules are version-gated: inertia on every body with mass, and the wheel spin sense. So the examples never show them, and validation does not check them against these files.
- **Plan:**
  - Add a `tools/upgrade.py` (or `svj upgrade`) that raises a file to the current version and reports what it cannot fill (estimates marked `_est`).
  - Run it on all examples.
  - Add a `--as-latest` option to `validate.py` that applies the current rules to any file.

### 6. No continuous integration
- There is no `.github/workflows`. The 511 tests and the validation of every example run only by hand.
- **Plan:** one GitHub Actions workflow that runs `pytest`, `validate.py` on `examples/` and `templates/`, and the mirror sync tests, on Windows and Linux. Windows would have caught bug 1.

### 7. Two copies of 21 modules
- `tools/*.py` and `svj-py/svj/*.py` are kept byte-identical by hand. Sync tests catch drift but not the cost of editing twice. Each copy also uses a different import style (`try: from svj import ...`).
- **Plan:** make `svj-py/svj` the only source and turn `tools/*.py` into small wrappers (`from svj.steeringcheck import main`). Do it in one change, with the sync tests replaced by import tests.

### 8. Line endings depend on each machine's settings
- There is no `.gitattributes`, so CRLF/LF handling relies on `core.autocrlf` on each machine. Every commit prints LF→CRLF warnings.
- **Plan:** add a `.gitattributes` (`* text=auto`, `*.json text eol=lf` or crlf as chosen, binaries `-text`) and renormalise once.

### 9. The README and project brief are behind the code
- README says the schema is v0.102. Its tool list omits 12 tools, among them `reference_check`, `steering_check`, `variant_check`, `chrono_convert`, `usd2gltf` and `gltf2usd`.
- The brief omits `chrono_convert`, `reference_check` and `steering_check`.
- **Plan:**
  - Generate the tool table from each tool's docstring, with a test that fails when a tool is missing from it.
  - State the current spec version in one place that is checked against `schema` and `validate.py`.

### 10. Spec layout
- Section order is 20a, 20b, 20, then 22–30, with §21 (Roadmap) last. There is no table of contents.
- The deprecated §9 (`suspension`, about 780 lines) sits in the main body.
- Six cross-references point to sections that do not exist: §9.2.2.1, §9.2.3.1–3 and §21.1. §6.4 is the STJ spec, so it should say so.
- **Plan:**
  - Renumber 20a and 20b into §20.
  - Move the roadmap and the deprecated §9 to annexes.
  - Add a generated TOC.
  - Add a test that every `§x.y` resolves.

### 11. Viewer
- It is a single 5,000-line HTML file on three.js r128 (2021) from a CDN. USD files use r180 modules and TinyUSDZ from jsDelivr, so the viewer needs a network connection and mixes two three.js versions.
- There are no automated tests beyond string checks.
- The TinyUSDZ reader (uncommitted at the time of this review) does not handle transparency (the Porsche glass shows noise), normal maps or other non-base-colour maps.
- **Plan:**
  - Upgrade the viewer to one current three.js. This removes the conversion layer and lets the USD path use TinyUSDZ's own three.js builder.
  - Add a smoke test that loads each example and a `.usdz` in a headless browser.
  - Later, split the file into modules.

### 12. Open simulator-team items
- **S5:** clutch capacity, driveline inertias, driver limits (needs spec fields).
- **S13:** spring motion ratios in the file against the solved geometry.
- **S14:** validator API, closed by item 2 above; the module-name clash with STJ's `validate` is still open.
- **S15:** `tire_model.py` friction-circle `Mz` (the unused `Dy` at line 227 marks it), the `LFZO = 0` and negative-pressure guards, and `Mx`.
- **S16:** override (item 4) and loop closure on the De Dion and torsion-beam examples.
- **S7** was closed by v0.113.

## P3: tidiness

- **Dead variables:** 11 in `chrono_convert.py`, `constraints_check.py`, `tire_model.py` and `usd2gltf.py` (pyflakes). Remove them, and add `pyflakes` to CI.
- **Chrono wishbone inertias:** they fail the triangle inequality in the Chrono source data itself (for example upper arm Ixx + Iyy = 0.0600 < Izz = 0.0627). The converter should say they come from the source, or move them to the nearest physical tensor with a note.
- **Package version:** `svj-py` is 0.2.0 and is not tied to the spec version. Decide on a rule and record it in the README.

## Suggested order

| Step | Work | Size |
|---|---|---|
| 1 | Bugs 1–3: UTF-8, errors vs warnings, packaged schema (one svj-py release) | small |
| 2 | CI workflow (item 6) and `.gitattributes` (item 8) | small |
| 3 | Override fix and override-aware `validate.py` (item 4) | small |
| 4 | Upgrade tool and examples to the current version (item 5) | medium |
| 5 | Single source for tools and the library (item 7) | medium |
| 6 | README, brief and spec layout (items 9, 10) | medium |
| 7 | S13 and S15 checks and fixes, then S5 spec fields (item 12) | medium |
| 8 | Viewer on one three.js version with a smoke test (item 11) | large |
