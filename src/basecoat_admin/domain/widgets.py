"""Which Basecoat markup a form widget gets."""

from dataclasses import dataclass, field
from enum import StrEnum


class WidgetKind(StrEnum):
    INPUT = "input"
    TEXTAREA = "textarea"
    SELECT = "select"
    CHECKBOX = "checkbox"
    RADIO = "radio"
    FILE = "file"
    OTHER = "other"


@dataclass(frozen=True, slots=True)
class WidgetStyle:
    css_class: str = ""
    attrs: dict[str, str] = field(default_factory=dict)


_CLASSES = {
    WidgetKind.INPUT: "input",
    WidgetKind.TEXTAREA: "textarea",
    WidgetKind.SELECT: "select",
    WidgetKind.CHECKBOX: "input",
    WidgetKind.RADIO: "input",
    WidgetKind.FILE: "input",
    WidgetKind.OTHER: "",
}


def style_for(kind: WidgetKind) -> WidgetStyle:
    return WidgetStyle(_CLASSES[kind])


def merge_classes(current: str | None, added: str) -> str:
    """Add classes, keeping the order and dropping repetitions."""
    return " ".join(dict.fromkeys(f"{current or ''} {added}".split()))
