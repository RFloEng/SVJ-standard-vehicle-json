"""
SVJ Override File Validator
============================
Resolves an *.svj-override.json file (SVJ_Spec.md §3.4) against its `base`
SVJ file, applies the RFC 7396 JSON Merge Patch, and validates the RESULT
with the same checks as any vehicle file (tools/validate.py, which also
accepts override files directly) — the resolved document must be a normal,
valid SVJ file.

Usage:
    python tools/validate_override.py <file.svj-override.json> [--show-resolved]

Options:
    --show-resolved   Print the fully resolved (base + patch) document to stdout.
    -h, --help        Show this help text and exit.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    import jsonschema
except ImportError:
    print("ERROR: jsonschema not installed. Run: pip install jsonschema", file=sys.stderr)
    sys.exit(2)


def merge_patch(target, patch):
    """RFC 7396 JSON Merge Patch."""
    if not isinstance(patch, dict):
        return patch
    if not isinstance(target, dict):
        target = {}
    result = dict(target)
    for key, value in patch.items():
        if value is None:
            result.pop(key, None)
        elif isinstance(value, dict):
            result[key] = merge_patch(result.get(key), value)
        else:
            result[key] = value
    return result


def resolve(override_path, override_doc, override_schema_path=None):
    """Check the override file's structure and apply its patch to its base.

    Returns (resolved_document, errors); the document is None when there are errors.
    """
    override_path = Path(override_path)
    if override_schema_path is None:
        override_schema_path = Path(__file__).resolve().parent.parent / "schema" / "svj-override.schema.json"
    with open(override_schema_path, encoding="utf-8") as f:
        schema = json.load(f)
    errors = [f"[{'.'.join(str(p) for p in e.absolute_path) or '<root>'}] {e.message}"
              for e in jsonschema.Draft7Validator(schema).iter_errors(override_doc)]
    if errors:
        return None, errors
    base_path = (override_path.parent / override_doc["_metadata"]["base"]).resolve()
    if not base_path.exists():
        return None, [f"base file not found: {base_path}"]
    with open(base_path, encoding="utf-8") as f:
        base_doc = json.load(f)
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "svj-py"))
    from svj.loader import _resolve_refs
    try:                                                     # §3.4 rule 2: the base's $refs are expanded first
        base_doc = _resolve_refs(base_doc, base_path.parent, set())
    except Exception as e:                                   # noqa: BLE001
        return None, [f"cannot resolve $ref in the base file: {e}"]
    return merge_patch(base_doc, override_doc["patch"]), []


def main(argv):
    args = [a for a in argv if not a.startswith("--")]

    if not args or "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0

    import validate

    with open(args[0], encoding="utf-8") as f:
        override_doc = json.load(f)
    if "--show-resolved" in argv:
        resolved, errors = resolve(args[0], override_doc)
        if not errors:
            print(json.dumps(resolved, indent=2))
    schema = validate.load_json(str(Path(__file__).resolve().parent.parent / "schema" / "svj.schema.json"))
    return 0 if validate.validate_file(args[0], schema, "--strict" in argv) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
