"""The README and the project brief name every tool, and the current spec version is the same everywhere."""
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _text(name):
    return (REPO / name).read_text(encoding="utf-8")


def test_every_tool_is_in_the_readme_and_the_brief():
    readme, brief = _text("README.md"), _text("SVJ_PROJECT_BRIEF.md")
    for tool in sorted((REPO / "tools").glob("*.py")):
        assert f"tools/{tool.name}" in readme, f"{tool.name} is missing from the README tool table"
        assert tool.name in brief, f"{tool.name} is missing from SVJ_PROJECT_BRIEF.md"


def test_current_version_is_the_same_everywhere():
    schema = json.loads(_text("schema/svj.schema.json"))
    versions = schema["properties"]["_metadata"]["properties"]["version"]["examples"]
    current = versions[-1]
    assert f"current spec is '{current}'" in _text("tools/validate.py")
    assert re.search(r"\| %s\s+\|" % re.escape(current), _text("spec/SVJ_Spec.md")), "no history row for the version"
    assert f'"version": "{current}",' in _text("spec/SVJ_Spec.md")
    assert f"current schema version is **{current}**" in _text("README.md")
    assert f"JSON Schema Draft-07 (v{current})" in _text("README.md")
    assert f"JSON Schema Draft-07 (v{current})" in _text("SVJ_PROJECT_BRIEF.md")
    assert f"## v0.99.3 → v{current} — Summary" in _text("SVJ_PROJECT_BRIEF.md")
    assert f"**v{current}**" in _text("SVJ_PROJECT_BRIEF.md")
    assert f"**v{current}**" in _text("CHANGELOG.md")


def test_library_versions_agree():
    import re as _re
    toml = _text("svj-py/pyproject.toml")
    init = _text("svj-py/svj/__init__.py")
    assert _re.search(r'^version = "(.+)"', toml, _re.M).group(1) == _re.search(r'__version__ = "(.+)"', init).group(1)
    schema = json.loads(_text("schema/svj.schema.json"))
    current = schema["properties"]["_metadata"]["properties"]["version"]["examples"][-1]
    assert f'SPEC_VERSION = "{current}"' in init, "svj.SPEC_VERSION is not the schema's newest version"
