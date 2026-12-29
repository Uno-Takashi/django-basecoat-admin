"""What the use cases need from the outside."""

from collections.abc import Iterable, Mapping
from typing import Any, Protocol

from ..domain.search import SearchResult


class Values(Protocol):
    """Turns a setting into its value for the current request."""

    def resolve(self, value: Any, *args: Any) -> Any:
        """A callable, or the dotted path of one, is called; anything else is returned unchanged."""

    def open(self, value: Any) -> tuple[Any, "Values"]:
        """The value of something with parts, and what resolves these. Paths count only in the settings."""

    def allows(self, permission: Any) -> bool:
        """Whether a permission callback agrees. No callback means yes."""


class ModelCatalogue(Protocol):
    """The models the current user may see."""

    def app_list(self) -> Iterable[Mapping[str, Any]]: ...

    def search_records(self, term: str, only: Iterable[str] | None, limit: int) -> Iterable[SearchResult]: ...
