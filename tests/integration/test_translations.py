"""Every text of the theme has a translation: from Django, or from the theme if Django has none."""

import ast
import re
from gettext import GNUTranslations
from pathlib import Path

import pytest
from django.utils.translation import gettext, override
from django.utils.translation.template import templatize

import basecoat_admin

PACKAGE = Path(basecoat_admin.__file__).parent
LANGUAGES = sorted(path.name for path in (PACKAGE / "locale").iterdir())
STRING = r"""((?:u?(?:"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')\s*)+)"""  # One string, or several in a row
CALL = re.compile(rf"\b(?:_|gettext|gettext_lazy)\(\s*{STRING}")
PLURAL = re.compile(rf"\bngettext(?:_lazy)?\(\s*{STRING},\s*{STRING}")
DJANGO_TEXT = re.compile(r"{% django_text ((?:\"[^\"]*\"\s+)+)")
SAME = {"%(class_name)s %(instance)s"}  # Nothing to translate


def texts() -> dict[str, str]:
    """Text -> the file where it is used."""
    found: dict[str, str] = {}
    for file in [*PACKAGE.rglob("*.html"), *PACKAGE.rglob("*.py")]:
        source = file.read_text()
        code = templatize(source) if file.suffix == ".html" else source
        for pattern in (CALL, PLURAL):
            for match in pattern.finditer(code):
                found.setdefault(ast.literal_eval(f"({match[1]})"), file.name)
        if file.suffix == ".html":
            for match in DJANGO_TEXT.finditer(source):
                # The tag takes the first wording that has a translation.
                found.setdefault(re.findall(r'"([^"]*)"', match[1])[0], file.name)
    return {text: name for text, name in found.items() if text not in SAME}


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_text_is_translated(language):
    with override(language):
        missing = {text: name for text, name in texts().items() if gettext(text) == text}
    assert missing == {}


@pytest.mark.parametrize("language", LANGUAGES)
def test_placeholders_are_kept(language):
    names = re.compile(r"%\((\w+)\)")
    with override(language):
        wrong = [t for t in texts() if set(names.findall(gettext(t))) != set(names.findall(t))]
    assert wrong == []


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_compiled_file_is_up_to_date(language):
    folder = PACKAGE / "locale" / language / "LC_MESSAGES"
    source = re.findall(
        rf"^msgid {STRING}(?:msgid_plural {STRING})?msgstr(?:\[0\])? {STRING}",
        (folder / "django.po").read_text(),
        re.MULTILINE,
    )
    with (folder / "django.mo").open("rb") as file:
        compiled = GNUTranslations(file)
    assert len(source) > 30
    for text, plural, translation in source[1:]:
        text, translation = ast.literal_eval(f"({text})"), ast.literal_eval(f"({translation})")
        found = compiled.ngettext(text, "", 1) if plural else compiled.gettext(text)
        assert found == translation


def test_the_texts_are_found():
    assert {"All applications", "Next page", "From", "Select all %(module_name)s", "Run"} <= set(texts())
