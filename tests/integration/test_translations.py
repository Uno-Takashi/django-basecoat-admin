"""Every text of the theme has a translation: from Django, or from the theme if Django has none."""

import ast
import re
from gettext import GNUTranslations
from pathlib import Path

import pytest
from django.utils.translation import to_language, to_locale
from django.utils.translation.template import templatize
from django.utils.translation.trans_real import translation

import basecoat_admin

PACKAGE = Path(basecoat_admin.__file__).parent
LANGUAGES = sorted(to_language(path.name) for path in (PACKAGE / "locale").iterdir())
STRING = r"""((?:u?(?:"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')\s*)+)"""  # One string, or several in a row
CALL = re.compile(rf"\b(?:_|gettext|gettext_lazy)\(\s*{STRING}")
IN_CONTEXT = re.compile(rf"\bpgettext(?:_lazy)?\(\s*{STRING},\s*{STRING}")
PLURAL = re.compile(rf"\bngettext(?:_lazy)?\(\s*{STRING},\s*{STRING}")
DJANGO_TEXT = re.compile(r"{% django_text ((?:\"[^\"]*\"\s+)+)")
SAME = {"%(class_name)s %(instance)s"}  # Nothing to translate


def texts() -> dict[str, str]:
    """Text -> the file where it is used. A context stands before its text, as in the catalogues."""
    found: dict[str, str] = {}
    for file in [*PACKAGE.rglob("*.html"), *PACKAGE.rglob("*.py")]:
        source = file.read_text(encoding="utf-8")
        code = templatize(source) if file.suffix == ".html" else source
        for pattern in (CALL, PLURAL):
            for match in pattern.finditer(code):
                found.setdefault(ast.literal_eval(f"({match[1]})"), file.name)
        for match in IN_CONTEXT.finditer(code):
            found.setdefault("\x04".join(ast.literal_eval(f"({part})") for part in match.groups()), file.name)
        if file.suffix == ".html":
            for match in DJANGO_TEXT.finditer(source):
                # The tag takes the first wording that has a translation.
                found.setdefault(re.findall(r'"([^"]*)"', match[1])[0], file.name)
    return {text: name for text, name in found.items() if text not in SAME}


def translations(text: str, language: str) -> list[str]:
    """The translation or its plural forms, also when they look like the English text."""
    catalog = translation(language)._catalog
    return [catalog[key] for key in (text, *((text, number) for number in range(6))) if key in catalog]


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_text_is_translated(language):
    assert {text: name for text, name in texts().items() if not translations(text, language)} == {}


@pytest.mark.parametrize("language", LANGUAGES)
def test_placeholders_are_kept(language):
    def names(*texts: str) -> set[str]:
        return {name for text in texts for name in re.findall(r"%\((\w+)\)", text)}

    assert [text for text in texts() if names(*translations(text, language)) != names(text)] == []


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_compiled_file_is_up_to_date(language):
    folder = PACKAGE / "locale" / to_locale(language) / "LC_MESSAGES"
    source = re.findall(
        rf"^(?:msgctxt {STRING})?msgid {STRING}(?:msgid_plural {STRING})?msgstr(?:\[0\])? {STRING}",
        (folder / "django.po").read_text(encoding="utf-8"),
        re.MULTILINE,
    )
    with (folder / "django.mo").open("rb") as file:
        compiled = GNUTranslations(file)
    assert len(source) > 30
    for context, text, plural, expected in source[1:]:
        key = "\x04".join(ast.literal_eval(f"({part})") for part in (context, text) if part)
        assert compiled._catalog[(key, 0) if plural else key] == ast.literal_eval(f"({expected})")


def test_the_texts_are_found():
    assert {"All applications", "date\x04From", "Select all %(module_name)s", "Run"} <= set(texts())
