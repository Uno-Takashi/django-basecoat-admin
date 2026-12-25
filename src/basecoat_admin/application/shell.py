"""Everything around the content of a page: navigation, tabs, account links and other menus."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from ..domain.labels import tone
from ..domain.navigation import (
    Location,
    NavGroup,
    NavItem,
    Tab,
    TabGroup,
    mark_current,
    mark_current_tab,
    visible_groups,
)
from .ports import Values


@dataclass(frozen=True, slots=True)
class MenuLink:
    title: Any
    link: str
    icon: str | None = None
    attrs: Mapping[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class Shell:
    """Builds the menus for one request."""

    values: Values
    here: Location
    index: str

    def tabs(self, declared: Any) -> tuple[TabGroup, ...]:
        groups = []
        for group in self.values.resolve(declared) or ():
            items = tuple(
                Tab(
                    title=self.values.resolve(item["title"]),
                    link=str(self.values.resolve(item["link"])),
                    active=self._active(item),
                )
                for item in self.values.resolve(group.get("items")) or ()
                if self.values.allows(item.get("permission"))
            )
            if not items:
                continue
            models: list[str] = []
            detail_models: list[str] = []
            for model in group.get("models") or ():
                if isinstance(model, str):
                    models.append(model.lower())
                else:
                    (detail_models if model.get("detail") else models).append(model["name"].lower())
            groups.append(
                TabGroup(
                    items=mark_current_tab(items, self.here, index=self.index),
                    models=tuple(models),
                    detail_models=tuple(detail_models),
                    page=group.get("page"),
                )
            )
        return tuple(groups)

    def navigation(self, declared: Any, tabs: Iterable[TabGroup] = ()) -> tuple[NavGroup, ...]:
        groups = (
            NavGroup(
                title=self.values.resolve(group.get("title")),
                items=self._items(self.values.resolve(group.get("items"))),
                collapsible=bool(group.get("collapsible")),
                separator=bool(group.get("separator")),
                badge=self.values.resolve(group.get("badge")),
                badge_variant=tone(group.get("badge_variant")),
            )
            for group in self.values.resolve(declared) or ()
        )
        return mark_current(visible_groups(groups), self.here, index=self.index, tabs=tabs)

    def links(self, declared: Any) -> tuple[MenuLink, ...]:
        return tuple(
            MenuLink(
                title=self.values.resolve(item.get("title")),
                link=str(self.values.resolve(item["link"])),
                icon=item.get("icon"),
                attrs=item.get("attrs"),
            )
            for item in self.values.resolve(declared) or ()
            if self.values.allows(item.get("permission"))
        )

    def _active(self, item: Mapping[str, Any]) -> bool | None:
        return bool(self.values.resolve(item["active"])) if "active" in item else None

    def _items(self, declared: Iterable[Mapping[str, Any]] | None) -> tuple[NavItem, ...]:
        found = []
        for item in declared or ():
            if not self.values.allows(item.get("permission")):
                continue
            link = str(self.values.resolve(item.get("link") or ""))
            items = self._items(self.values.resolve(item.get("items")))
            if item.get("items") and not items and not link:
                continue  # A menu without a permitted entry
            found.append(
                NavItem(
                    title=self.values.resolve(item["title"]),
                    link=link,
                    icon=item.get("icon"),
                    badge=self.values.resolve(item.get("badge")),
                    badge_variant=tone(item.get("badge_variant")),
                    active=self._active(item),
                    target=item.get("target"),
                    items=items,
                )
            )
        return tuple(found)
