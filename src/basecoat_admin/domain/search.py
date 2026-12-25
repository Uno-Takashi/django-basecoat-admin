"""Matching for the command search."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class SearchResult:
    title: str
    description: str = ""
    link: str = ""
    icon: str | None = None


def match_models(app_list: Iterable[Mapping[str, Any]], term: str) -> list[SearchResult]:
    """Models whose name, or whose app's name, contains the term. Name matches come first."""
    term = term.casefold()
    by_name: list[SearchResult] = []
    by_app: list[SearchResult] = []
    for app in app_list:
        app_matches = term in str(app["name"]).casefold()
        for model in app["models"]:
            link = model.get("admin_url")
            if not link:
                continue
            result = SearchResult(str(model["name"]), str(app["name"]), str(link), "table-2")
            if term in str(model["name"]).casefold():
                by_name.append(result)
            elif app_matches:
                by_app.append(result)
    return by_name + by_app
