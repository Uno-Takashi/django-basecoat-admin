"""`scripts/release.py`, which the release workflow runs."""

import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

import basecoat_admin

ROOT = Path(__file__).parents[2]
CHANGELOG = """# Changelog

About the format.

## Unreleased

What is new in
two lines.

- A change
- Another one that is
  longer

## 1.2.3 (2026-01-31)

- An old one
"""


@pytest.fixture
def project(tmp_path):
    """A repository with nothing but the files that a release changes."""
    (tmp_path / "scripts").mkdir()
    shutil.copy(ROOT / "scripts/release.py", tmp_path / "scripts")
    package = tmp_path / "src/basecoat_admin/__init__.py"
    package.parent.mkdir(parents=True)
    package.write_text('"""About."""\n\n__version__ = "1.2.3"\n', encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8")
    return tmp_path


def run(project, bump):
    command = [sys.executable, "scripts/release.py", bump, "notes.md"]
    return subprocess.run(command, cwd=project, capture_output=True, text=True, check=False)


@pytest.mark.parametrize(("bump", "version"), [("patch", "1.2.4"), ("minor", "1.3.0"), ("major", "2.0.0")])
def test_next_version(project, bump, version):
    days = [datetime.now(timezone.utc).date()]
    result = run(project, bump)
    days.append(datetime.now(timezone.utc).date())
    assert result.stdout == f"{version}\n"
    package = (project / "src/basecoat_admin/__init__.py").read_text(encoding="utf-8")
    assert package == f'"""About."""\n\n__version__ = "{version}"\n'
    changelog = (project / "CHANGELOG.md").read_text(encoding="utf-8")
    assert changelog in [CHANGELOG.replace("Unreleased", f"{version} ({day})") for day in days]


def test_notes(project):
    run(project, "minor")
    notes = (project / "notes.md").read_text(encoding="utf-8")
    assert notes.startswith(
        "What is new in two lines.\n\n- A change\n- Another one that is longer\n\n```bash\npip install "
    )
    assert "/tree/v1.3.0/docs" in notes
    assert "old one" not in notes


def test_notes_keep_blocks_and_numbers(project):
    entry = """How to change:

1. First, which is
   longer
2. Then `one`
   `two`

```python
a = 1
b = 2
```

* Another
* list
"""
    (project / "CHANGELOG.md").write_text(
        f"## Unreleased\n\n{entry}\n## 1.2.3 (2026-01-31)\n", encoding="utf-8"
    )
    assert run(project, "minor").returncode == 0
    notes = (project / "notes.md").read_text(encoding="utf-8")
    unwrapped = entry.replace("is\n   longer", "is longer").replace("`one`\n   `two`", "`one` `two`")
    assert notes.startswith(unwrapped)


@pytest.mark.parametrize("entry", ["", "## Unreleased\n\n"])
def test_nothing_to_release(project, entry):
    changelog = f"# Changelog\n\n{entry}## 1.2.3 (2026-01-31)\n\n- An old one\n"
    (project / "CHANGELOG.md").write_text(changelog, encoding="utf-8")
    result = run(project, "patch")
    assert result.returncode == 1
    assert "no changes" in result.stderr
    assert '"1.2.3"' in (project / "src/basecoat_admin/__init__.py").read_text(encoding="utf-8")


def test_the_changelog_knows_the_version():
    entries = re.findall(r"^## (.+)$", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.MULTILINE)
    released = [entry for entry in entries if entry != "Unreleased"]
    assert entries[-len(released) :] == released
    assert re.fullmatch(re.escape(basecoat_admin.__version__) + r" \(\d{4}-\d{2}-\d{2}\)", released[0])
