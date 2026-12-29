from functools import cached_property
from typing import Any

from django.core.paginator import Page, Paginator


class InfinitePage(Page):
    def has_next(self) -> bool:
        """A full page may be the last one. Then the next one is empty."""
        return len(self.object_list) >= self.paginator.per_page


class InfinitePaginator(Paginator):
    """Does not count the rows, for tables where counting is slow. Lists show previous and next only."""

    is_infinite = True

    @cached_property
    def count(self) -> int:
        return 9_999_999_999

    def _get_page(self, *args: Any, **kwargs: Any) -> InfinitePage:
        return InfinitePage(*args, **kwargs)
