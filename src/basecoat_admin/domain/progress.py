"""Parts of a progress bar."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from .labels import tone


@dataclass(frozen=True, slots=True)
class Part:
    value: float
    """Percent of the whole bar."""
    start: float = 0
    title: Any = ""
    tone: str = ""
    css_class: str = ""


def progress_parts(items: Iterable[Mapping[str, Any]]) -> list[Part]:
    """The items one after the other. What does not fit into 100 percent is cut off."""
    parts: list[Part] = []
    start = 0.0
    for item in items:
        value = min(max(float(item.get("value") or 0), 0), 100 - start)
        color = item.get("color")
        parts.append(
            Part(
                value,
                start,
                item.get("title") or "",
                tone(color) if color else "",
                item.get("progress_class") or "",
            )
        )
        start += value
    return parts
