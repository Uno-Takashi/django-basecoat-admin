"""Actions: their description and how they are grouped into buttons and menus."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class ActionVariant(StrEnum):
    DEFAULT = "default"
    PRIMARY = "primary"
    SUCCESS = "success"
    INFO = "info"
    WARNING = "warning"
    DANGER = "danger"

    @property
    def button(self) -> str:
        """The value of Basecoat's `data-variant` for a button."""
        return _BUTTONS[self]


_BUTTONS = {
    ActionVariant.DEFAULT: "outline",
    ActionVariant.PRIMARY: "primary",
    ActionVariant.SUCCESS: "success",
    ActionVariant.INFO: "info",
    ActionVariant.WARNING: "warning",
    ActionVariant.DANGER: "destructive",
}


@dataclass(frozen=True, slots=True)
class ActionSpec:
    name: str
    title: Any
    path: str = ""
    icon: str | None = None
    variant: ActionVariant = ActionVariant.DEFAULT
    has_dialog: bool = False
    post: bool = False
    attrs: Mapping[str, Any] = field(default_factory=dict)
    in_menu: bool = True

    is_menu = False


@dataclass(frozen=True, slots=True)
class ActionMenu:
    title: Any
    items: tuple[ActionSpec, ...]
    icon: str | None = None
    variant: ActionVariant = ActionVariant.DEFAULT

    is_menu = True


type Declared = str | Mapping[str, Any]


def action_names(declared: Iterable[Declared] | None) -> list[str]:
    """The names in a declaration, with menus flattened, each once."""
    names: dict[str, None] = {}
    for entry in declared or ():
        if isinstance(entry, str):
            names[entry] = None
        else:
            names.update(dict.fromkeys(entry["items"]))
    return list(names)


def arrange(
    declared: Iterable[Declared] | None, permitted: Mapping[str, ActionSpec]
) -> Sequence[ActionSpec | ActionMenu]:
    """The declared structure without the actions that are not permitted. Empty menus disappear."""
    result: list[ActionSpec | ActionMenu] = []
    for entry in declared or ():
        if isinstance(entry, str):
            if entry in permitted:
                result.append(permitted[entry])
        elif items := tuple(permitted[name] for name in entry["items"] if name in permitted):
            result.append(
                ActionMenu(
                    title=entry["title"],
                    items=items,
                    icon=entry.get("icon"),
                    variant=ActionVariant(entry.get("variant") or ActionVariant.DEFAULT),
                )
            )
    return result
