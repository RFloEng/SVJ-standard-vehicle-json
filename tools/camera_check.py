#!/usr/bin/env python3
"""Command-line entry for ``svj.cameras``. The code lives in ``svj-py/svj/cameras.py``."""
import runpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "svj-py"))
from svj import cameras as _module  # noqa: E402

if __name__ == "__main__":
    runpy.run_path(_module.__file__, run_name="__main__")
else:
    sys.modules[__name__] = _module     # `import camera_check` gives the library module itself
