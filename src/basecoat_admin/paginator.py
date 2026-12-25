from functools import cached_property

from django.core.paginator import Paginator


class InfinitePaginator(Paginator):
    """Does not count the rows, for tables where counting is slow. Lists show previous and next only."""

    is_infinite = True

    @cached_property
    def count(self) -> int:
        return 9_999_999_999
