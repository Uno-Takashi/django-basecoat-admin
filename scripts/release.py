"""Turns "Unreleased" in the changelog into the next version. The workflow "Release" runs it.

`python scripts/release.py minor NOTES.md` writes the version and the date of today into the package and the
changelog, and the notes for GitHub into `NOTES.md`. It prints the version.
"""

import argparse
import re
from datetime import datetime, timezone
from pathlib import Path

NAME = "django-basecoat-admin"
ROOT = Path(__file__).parents[1]
PACKAGE = ROOT / "src/basecoat_admin/__init__.py"
CHANGELOG = ROOT / "CHANGELOG.md"
NOTES = """{entry}

```bash
pip install {name}
```

[Preview](https://{name}.u-not.app/) · [Documentation](https://github.com/Uno-Takashi/{name}/tree/v{version}/docs)
"""


def next_version(current: str, bump: str) -> str:
    major, minor, patch = (int(part) for part in current.split("."))
    return {
        "major": f"{major + 1}.0.0",
        "minor": f"{major}.{minor + 1}.0",
        "patch": f"{major}.{minor}.{patch + 1}",
    }[bump]


def unreleased(changelog: str) -> str:
    entry = re.search(r"^## Unreleased\n(.*?)(?=^## |\Z)", changelog, re.MULTILINE | re.DOTALL)
    if not entry or not entry[1].strip():
        raise SystemExit("CHANGELOG.md has no changes under '## Unreleased'.")
    return entry[1].strip()


def unwrap(text: str) -> str:
    """One line for each paragraph and list item, because GitHub shows the line breaks of release notes."""
    parts = re.split(r"(^```.*?^```$)", text, flags=re.MULTILINE | re.DOTALL)
    # Every second part is a block of code.
    parts[::2] = [re.sub(r"(?<=\S)\n *(?=\S)(?![#>|]|[-*+] |\d+\. )", " ", part) for part in parts[::2]]
    return "".join(parts)


def release(bump: str, notes: Path) -> str:
    package = PACKAGE.read_text(encoding="utf-8")
    changelog = CHANGELOG.read_text(encoding="utf-8")
    current = re.search(r'__version__ = "(.+)"', package)[1]
    version = next_version(current, bump)
    entry = unreleased(changelog)
    today = datetime.now(timezone.utc).date()

    PACKAGE.write_text(package.replace(f'"{current}"', f'"{version}"'), encoding="utf-8")
    CHANGELOG.write_text(
        changelog.replace("## Unreleased\n", f"## {version} ({today})\n", 1), encoding="utf-8"
    )
    notes.write_text(NOTES.format(entry=unwrap(entry), name=NAME, version=version), encoding="utf-8")
    return version


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    parser.add_argument("bump", choices=["patch", "minor", "major"])
    parser.add_argument("notes", type=Path)
    options = parser.parse_args()
    print(release(options.bump, options.notes))
