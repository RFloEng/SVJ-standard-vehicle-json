"""Override files (spec §3.4): tools/validate.py checks what they resolve to."""
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXAMPLES = REPO / "examples"


def run(tool, *args):
    r = subprocess.run([sys.executable, str(REPO / "tools" / tool), *map(str, args)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout + r.stderr


def override(tmp_path, patch, base=None):
    p = tmp_path / "v.svj-override.json"
    p.write_text(json.dumps({"_metadata": {"specification": "SVJ-OVERRIDE", "version": "0.113",
                                           "base": str(base or EXAMPLES / "bmw_e30_325i_semi_trailing.svj.json")},
                             "patch": patch}), encoding="utf-8")
    return p


def test_shipped_overrides_validate_with_both_tools():
    files = sorted(EXAMPLES.glob("*.svj-override.json"))
    assert files
    for f in files:
        for tool in ("validate.py", "validate_override.py"):
            code, out = run(tool, f)
            assert code == 0 and "resolved document" in out, out


def test_a_bad_resolved_document_fails(tmp_path):
    code, out = run("validate.py", override(tmp_path, {"chassis": {"mass_total": "heavy"}}))
    assert code == 1 and "mass_total" in out, out


def test_a_missing_base_fails(tmp_path):
    code, out = run("validate.py", override(tmp_path, {}, base="nope.svj.json"))
    assert code == 1 and "base file not found" in out, out


def test_show_resolved(tmp_path):
    code, out = run("validate_override.py", override(tmp_path, {"steering": {"overall_ratio": 12.5}}), "--show-resolved")
    assert code == 0 and '"overall_ratio": 12.5' in out, out
