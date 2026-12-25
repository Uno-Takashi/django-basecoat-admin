"""The command search."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from ..domain.search import SearchResult, match_models
from .ports import ModelCatalogue, Values

LIMIT_PER_SOURCE = 20


@dataclass(frozen=True, slots=True)
class SearchAdmin:
    catalogue: ModelCatalogue
    values: Values

    def __call__(self, term: str, *, search_models: Any = False, callback: Any = None) -> list[SearchResult]:
        """Models by name, then the project's own results, then records if they are enabled.

        `search_models` is a boolean or a list of `app.model` names.
        """
        term = term.strip()
        if not term:
            return []
        results = match_models(self.catalogue.app_list(), term)[:LIMIT_PER_SOURCE]
        if callback:
            results.extend(self.values.resolve(callback, term) or ())
        enabled = self.values.resolve(search_models)
        if enabled:
            only: Iterable[str] | None = None if enabled is True else [str(name).lower() for name in enabled]
            results.extend(self.catalogue.search_records(term, only, LIMIT_PER_SOURCE))
        return results
