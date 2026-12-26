"""Which navigation item or tab is the current one."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any
from urllib.parse import parse_qs, urlsplit


@dataclass(frozen=True, slots=True)
class Location:
    """The address of a page or a link, without host and fragment."""

    path: str
    query: Mapping[str, Sequence[str]] = field(default_factory=dict)

    @classmethod
    def parse(cls, url: str) -> "Location":
        parts = urlsplit(url)
        return cls(parts.path, parse_qs(parts.query, keep_blank_values=True))

    def contains(self, other: "Location", *, index: str) -> bool:
        """Whether `other` is this page or a page below it.

        The admin index is above everything, so it only contains itself.
        """
        if not self.path:
            return False
        if self.path == other.path:
            return True
        if self.path == index:
            return False
        return other.path.startswith(self.path.rstrip("/") + "/")

    def query_matches(self, other: "Location") -> bool:
        """Whether every parameter of this link has the same values in `other`."""
        return all(list(other.query.get(name, ())) == list(values) for name, values in self.query.items())


@dataclass(frozen=True, slots=True)
class NavItem:
    title: Any
    link: str
    icon: str | None = None
    badge: Any = None
    badge_variant: str = "secondary"
    active: bool | None = None
    """`None` means: decide from the address."""
    target: str | None = None
    items: tuple["NavItem", ...] = ()

    @property
    def is_open(self) -> bool:
        """Whether a nested list has to be shown."""
        return any(item.active or item.is_open for item in self.items)


@dataclass(frozen=True, slots=True)
class NavGroup:
    title: Any = None
    items: tuple[NavItem, ...] = ()
    collapsible: bool = False
    separator: bool = False
    badge: Any = None
    badge_variant: str = "secondary"

    @property
    def is_open(self) -> bool:
        return not self.collapsible or any(item.active or item.is_open for item in self.items)


@dataclass(frozen=True, slots=True)
class Tab:
    title: Any
    link: str
    active: bool | None = None


@dataclass(frozen=True, slots=True)
class TabGroup:
    items: tuple[Tab, ...]
    models: tuple[str, ...] = ()
    detail_models: tuple[str, ...] = ()
    page: str | None = None


def _all_items(items: Iterable[NavItem]) -> Iterable[NavItem]:
    for item in items:
        yield item
        yield from _all_items(item.items)


def _best_link(items: Iterable[NavItem | Tab], here: Location, index: str) -> str | None:
    """The most specific link that contains the page, so `/a/` loses to `/a/b/`."""
    best: tuple[int, int] | None = None
    link = None
    for item in items:
        if item.active is not None:
            continue
        target = Location.parse(item.link)
        if target.contains(here, index=index) and target.query_matches(here):
            score = (len(target.path), len(target.query))
            if best is None or score > best:
                best, link = score, item.link
    return link


def _link_beside(links: Iterable[str], tabs: Iterable[TabGroup], here: Location, index: str) -> str | None:
    """The one of `links` that leads to a tab beside the page."""
    links = set(links)
    for group in tabs:
        beside = [tab.link for tab in group.items]
        if any(Location.parse(link).contains(here, index=index) for link in beside) and (
            found := next((link for link in beside if link in links), None)
        ):
            return found
    return None


def mark_current(
    groups: Iterable[NavGroup], here: Location, *, index: str, tabs: Iterable[TabGroup] = ()
) -> tuple[NavGroup, ...]:
    """Decide `active` for every item. At most one address is current, unless items say otherwise.

    A page that is reached through a tab keeps the item active that links to one of the tabs beside it.
    """
    groups = tuple(groups)
    flat = [item for group in groups for item in _all_items(group.items)]
    current = _best_link(flat, here, index) or _link_beside((item.link for item in flat), tabs, here, index)

    def decide(item: NavItem) -> NavItem:
        active = item.active if item.active is not None else item.link == current
        return replace(item, active=active, items=tuple(decide(child) for child in item.items))

    return tuple(replace(group, items=tuple(decide(item) for item in group.items)) for group in groups)


def mark_current_tab(items: Iterable[Tab], here: Location, *, index: str) -> tuple[Tab, ...]:
    """Decide `active` for the tabs of one group: the longest path, then the most parameters, wins."""
    items = tuple(items)
    current = _best_link(items, here, index)
    return tuple(
        replace(tab, active=tab.active if tab.active is not None else tab.link == current) for tab in items
    )


def visible_groups(groups: Iterable[NavGroup]) -> tuple[NavGroup, ...]:
    """Groups that still have items after the permission checks."""
    return tuple(group for group in groups if group.items)
