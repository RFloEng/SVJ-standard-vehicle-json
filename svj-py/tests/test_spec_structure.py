"""spec/SVJ_Spec.md: the sections run in order, every §x.y it cites exists, and the table of contents is current."""
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SPEC = (REPO / "spec" / "SVJ_Spec.md").read_text(encoding="utf-8")


def _body():
    """The spec without fenced code blocks."""
    out, fence = [], False
    for line in SPEC.splitlines():
        if line.startswith("```"):
            fence = not fence
        elif not fence:
            out.append(line)
    return out


def test_sections_run_in_order():
    nums = [int(m.group(1)) for line in _body() if (m := re.match(r"## (\d+)\. ", line))]
    assert nums == list(range(1, 31)), nums
    titles = [line for line in _body() if line.startswith("## ")]
    assert titles[-2].startswith("## Annex A") and titles[-1].startswith("## Annex B")


def test_every_cited_section_exists():
    lines = _body()
    heads = {m.group(1) for line in lines if (m := re.match(r"#{2,6} (\d+(?:\.\d+)*)\.? ", line))}
    missing = {}
    for n, line in enumerate(lines, 1):
        for m in re.finditer(r"(?<!STJ )§\s?(\d+(?:\.\d+)*)", line):
            if m.group(1) not in heads:
                missing.setdefault(m.group(1), []).append(n)
    assert not missing, f"sections cited but not in the spec: {missing}"


def test_table_of_contents_is_current():
    r = subprocess.run([sys.executable, str(REPO / "tools" / "spec_toc.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
