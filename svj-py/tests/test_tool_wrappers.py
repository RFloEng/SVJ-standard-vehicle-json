"""tools/*.py that have a library module are wrappers around it: svj-py/svj is the only source."""
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
WRAPPERS = {
    "anti_roll_bar": "antirollbar",
    "assemble": "assemble",
    "camera_check": "cameras", "script_check": "scripts",
    "chrono_convert": "chronoconvert",
    "collision_check": "collision",
    "constraints_check": "constraints",
    "convert_frame": "frame",
    "drivetrain_check": "drivetrain",
    "engine_check": "engine",
    "leaf_pack": "leafpack",
    "loop_solver": "loopsolver",
    "migrate_suspension": "migrate_suspension",
    "multiaxle_check": "multiaxle",
    "multibody_check": "multibody",
    "powertrain_check": "powertrain",
    "reference_check": "referencecheck",
    "setup_check": "setups",
    "steering_check": "steeringcheck",
    "suspension_view": "suspension_view",
    "tire_model": "tiremodel",
    "torsion_beam": "torsionbeam",
    "variant_check": "variants",
}


@pytest.mark.parametrize("tool, module", WRAPPERS.items())
def test_import_gives_the_library_module(tool, module):
    code = f"import sys; sys.path.insert(0, 'tools'); import {tool}, svj.{module}; assert {tool} is svj.{module}"
    r = subprocess.run([sys.executable, "-c", code], cwd=REPO, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr


@pytest.mark.parametrize("tool", WRAPPERS)
def test_runs_as_a_script(tool):
    """Without arguments every tool prints its usage (or help) instead of failing."""
    r = subprocess.run([sys.executable, str(REPO / "tools" / f"{tool}.py")], cwd=REPO, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    out = r.stdout + r.stderr
    assert "Traceback" not in out and "Warning" not in out, out
    assert "usage" in out.lower() or "python " in out, out
