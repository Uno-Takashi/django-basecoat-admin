"""Everything around the content of a page: navigation, tabs, account links and other menus."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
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
        entries, inside = self._open(declared)
        groups = (inside._tab_group(group) for group in entries)
        return tuple(group for group in groups if group.items)

    def navigation(self, declared: Any, tabs: Iterable[TabGroup] = ()) -> tuple[NavGroup, ...]:
        entries, inside = self._open(declared)
        groups = (inside._group(group) for group in entries)
        return mark_current(visible_groups(groups), self.here, index=self.index, tabs=tabs)

    def links(self, declared: Any) -> tuple[MenuLink, ...]:
        entries, inside = self._open(declared)
        return tuple(
            MenuLink(
                title=inside.values.resolve(item.get("title")),
                link=str(inside.values.resolve(item["link"])),
                icon=item.get("icon"),
                attrs=item.get("attrs"),
            )
            for item in entries
            if inside.values.allows(item.get("permission"))
        )

    def _open(self, declared: Any) -> tuple[Iterable[Mapping[str, Any]], "Shell"]:
        """The entries, and the shell that reads them."""
        entries, values = self.values.open(declared)
        return entries or (), replace(self, values=values)

    def _active(self, item: Mapping[str, Any]) -> bool | None:
        return bool(self.values.resolve(item["active"])) if "active" in item else None

    def _tab_group(self, group: Mapping[str, Any]) -> TabGroup:
        entries, inside = self._open(group.get("items"))
        items = (
            Tab(
                title=inside.values.resolve(item["title"]),
                link=str(inside.values.resolve(item["link"])),
                active=inside._active(item),
            )
            for item in entries
            if inside.values.allows(item.get("permission"))
        )
        models, detail_models = _tab_models(group.get("models") or ())
        return TabGroup(
            items=mark_current_tab(items, self.here, index=self.index),
            models=models,
            detail_models=detail_models,
            page=group.get("page"),
        )

    def _group(self, group: Mapping[str, Any]) -> NavGroup:
        return NavGroup(
            title=self.values.resolve(group.get("title")),
            items=self._items(group.get("items")),
            collapsible=bool(group.get("collapsible")),
            separator=bool(group.get("separator")),
            badge=self.values.resolve(group.get("badge")),
            badge_variant=tone(group.get("badge_variant")),
        )

    def _items(self, declared: Any) -> tuple[NavItem, ...]:
        entries, inside = self._open(declared)
        items = (inside._item(item) for item in entries if inside.values.allows(item.get("permission")))
        return tuple(item for item in items if item is not None)

    def _item(self, item: Mapping[str, Any]) -> NavItem | None:
        """`None` for a menu without a permitted entry."""
        link = str(self.values.resolve(item.get("link") or ""))
        items = self._items(item.get("items"))
        if item.get("items") and not items and not link:
            return None
        return NavItem(
            title=self.values.resolve(item["title"]),
            link=link,
            icon=item.get("icon"),
            badge=self.values.resolve(item.get("badge")),
            badge_variant=tone(item.get("badge_variant")),
            active=self._active(item),
            target=item.get("target"),
            items=items,
        )


def _tab_models(declared: Iterable[str | Mapping[str, Any]]) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The models whose lists show the tabs, and those whose forms do."""
    entries = [{"name": entry} if isinstance(entry, str) else entry for entry in declared]
    lists = tuple(entry["name"].lower() for entry in entries if not entry.get("detail"))
    details = tuple(entry["name"].lower() for entry in entries if entry.get("detail"))
    return lists, details
