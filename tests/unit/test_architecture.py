"""The dependency rule: domain <- application <- everything that knows Django."""

import ast
from pathlib import Path

import pytest

import basecoat_admin

ROOT = Path(basecoat_admin.__file__).parent
STANDARD_LIBRARY = {
    "collections",
    "colorsys",
    "dataclasses",
    "enum",
    "hashlib",
    "itertools",
    "math",
    "re",
    "typing",
    "urllib",
}
ALLOWED = {
    "domain": {"domain"},
    "application": {"domain", "application"},
}


def imported_modules(file: Path) -> set[str]:
    """Absolute names; relative imports are resolved against the package."""
    package = file.relative_to(ROOT.parent).parent.parts
    names = set()
    for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package[: len(package) - node.level + 1]
                names.add(".".join([*base, node.module or ""]).rstrip("."))
            else:
                names.add(node.module)
    return names


@pytest.mark.parametrize(
    "file",
    [file for layer in ALLOWED for file in sorted((ROOT / layer).glob("*.py"))],
    ids=lambda file: f"{file.parent.name}/{file.name}",
)
def test_inner_layers_only_import_inwards(file):
    allowed = ALLOWED[file.parent.name]
    for name in imported_modules(file):
        top, *rest = name.split(".")
        if top == "basecoat_admin":
            assert rest[:1], f"{file.name} imports the package itself"
            assert rest[0] in allowed, f"{file.name} imports {name}"
        else:
            assert top in STANDARD_LIBRARY, f"{file.name} imports {name}"
