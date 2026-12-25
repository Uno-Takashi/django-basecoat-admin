"""The documents name everything that exists, and nothing that does not."""

import ast
import importlib
import inspect
import re
import textwrap
from pathlib import Path

import pytest

import basecoat_admin
from basecoat_admin.adapters.settings import DEFAULTS, IGNORED
from basecoat_admin.domain.theme import STYLES

ROOT = Path(__file__).parents[2]
PACKAGE = Path(basecoat_admin.__file__).parent
DOCUMENTS = [ROOT / "README.md", ROOT / "CHANGELOG.md", *sorted((ROOT / "docs").glob("*.md"))]
BLOCK = re.compile(r"^( *)```(\w+)\n(.*?)^\1```$", re.MULTILINE | re.DOTALL)


def text(name: str) -> str:
    return (ROOT / "docs" / name).read_text(encoding="utf-8")


def blocks(document: Path, language: str) -> list[str]:
    return [
        textwrap.dedent(code)
        for _, found, code in BLOCK.findall(document.read_text(encoding="utf-8"))
        if found == language
    ]


def anchors(document: Path) -> set[str]:
    """The names that GitHub gives to headings."""
    headings = re.findall(r"^#+ (.+)$", document.read_text(encoding="utf-8"), re.MULTILINE)
    return {re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-") for heading in headings}


@pytest.mark.parametrize("document", DOCUMENTS, ids=lambda document: document.name)
def test_links(document):
    for target in re.findall(r"\]\(([^)\s]+)\)", document.read_text(encoding="utf-8")):
        if not target.startswith("http"):
            path, _, anchor = target.partition("#")
            linked = (document.parent / path).resolve() if path else document
            assert linked.exists(), target
            assert not anchor or anchor in anchors(linked), target


@pytest.mark.parametrize("document", DOCUMENTS, ids=lambda document: document.name)
def test_python_examples(document):
    for code in blocks(document, "python"):
        # Parts of a dictionary are shown without the rest of it.
        tree = ast.parse(f"{{\n{code}\n}}" if code.startswith('"') else code)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("basecoat_admin"):
                module = importlib.import_module(node.module)
                for name in node.names:
                    assert hasattr(module, name.name), f"{node.module}.{name.name}"


def test_every_setting_is_described():
    settings = text("settings.md")
    documented = set(re.findall(r"`([A-Z]+(?:_[A-Z]+)*)`", settings))
    assert DEFAULTS.keys() - documented == set()
    assert documented - DEFAULTS.keys() - IGNORED - {"BASECOAT_ADMIN", "LANGUAGES"} == set()
    for key in ("COMMAND", "SIDEBAR", "LOGIN", "ACCOUNT", "LANGUAGES"):
        for option in DEFAULTS[key]:
            assert f"`{option}`" in settings, f"{key}: {option}"
    for style in STYLES:
        assert f"`{style}`" in settings


def own_options(cls: type) -> set[str]:
    """Public attributes that are neither Django's nor methods."""
    return {
        name
        for base in cls.__mro__
        if base.__module__.startswith("basecoat_admin")
        for name, value in vars(base).items()
        if not name.startswith("_") and not inspect.isroutine(value) and name not in {"checks_class", "media"}
    }


def test_every_option_is_described():
    from basecoat_admin.admin import ModelAdmin, StackedInline

    everything = text("lists.md") + text("actions.md") + text("forms.md")
    for name in own_options(ModelAdmin):
        assert f"`{name}`" in everything, name
    for name in own_options(StackedInline):
        assert f"`{name}`" in text("forms.md"), name


def test_every_filter_and_widget_is_described():
    from django.contrib.admin import ListFilter
    from django.forms import Widget

    from basecoat_admin import widgets
    from basecoat_admin.contrib.filters import admin as filters

    helpers = {"ChoiceFilter", "FormFieldFilter", "FormFilter", "InputFilter", "TypedFilter"}
    names = {
        name
        for name, value in vars(filters).items()
        if inspect.isclass(value) and value.__module__ == filters.__name__ and issubclass(value, ListFilter)
    } - helpers
    assert {name for name in names if f"`{name}`" not in text("lists.md")} == set()
    assert f"{len(names)} filters" in (ROOT / "README.md").read_text(encoding="utf-8")
    for name, value in vars(widgets).items():
        if inspect.isclass(value) and value.__module__ == widgets.__name__ and issubclass(value, Widget):
            assert f"`{name}`" in text("forms.md"), name


def test_every_component_is_described():
    folder = PACKAGE / "templates" / "basecoat_admin" / "components"
    for template in folder.rglob("*.html"):
        assert f"`{template.relative_to(folder).as_posix()}`" in text("components.md"), template


CONTRACT = (ROOT / "specs/001-basecoat-admin-theme/contracts/public-api.md").read_text(encoding="utf-8")


def test_what_the_contract_names_exists():
    rows = re.findall(r"^\| `(basecoat_admin[\w.]*)` \| (.+) \|$", CONTRACT, re.MULTILINE)
    assert len(rows) > 10
    for module, names in rows:
        loaded = importlib.import_module(module)
        for name in re.findall(r"`([A-Za-z_]+)`", re.sub(r"\(.*?\)", "", names)):
            assert hasattr(loaded, name), f"{module}.{name}"


def test_the_contract_is_complete():
    from basecoat_admin import widgets
    from basecoat_admin.admin import ModelAdmin, StackedInline
    from basecoat_admin.contrib.filters import admin as filters
    from basecoat_admin.contrib.forms import widgets as more_widgets

    names = set(re.findall(r"`([\w/]+)`", CONTRACT))
    model_admin, inlines = (
        set(re.findall(r"`(\w+)`", re.search(rf"^{title} options:(.*?)\n\n", CONTRACT, re.M | re.S)[1]))
        for title in ("`ModelAdmin`", "Inline")
    )
    assert own_options(ModelAdmin) == model_admin
    assert own_options(StackedInline) == inlines
    assert DEFAULTS.keys() <= names
    components = PACKAGE / "templates" / "basecoat_admin" / "components"
    assert {
        path.relative_to(components).with_suffix("").as_posix() for path in components.rglob("*.html")
    } <= names
    for module in (widgets, more_widgets):
        public = {
            name
            for name, value in vars(module).items()
            if inspect.isclass(value) and value.__module__ == module.__name__
        }
        assert {name for name in public if not name.startswith("_")} <= names, module.__name__
    assert filters.__name__ in CONTRACT
