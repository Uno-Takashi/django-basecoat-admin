"""Data for Chart.js, and the same numbers as a table for everybody who does not see the chart."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from django.core.serializers.json import DjangoJSONEncoder
from django.utils.formats import localize


@dataclass(frozen=True, slots=True)
class Chart:
    data: str
    options: str
    headers: list[Any]
    rows: list[list[Any]]


def _load(value: Any) -> Mapping[str, Any]:
    return (json.loads(value) if isinstance(value, str) and value else value) or {}


def _cell(points: Any, index: int, suffix: str) -> str:
    """One number, a range `[from, to]`, or the `y` of `{"x": ..., "y": ...}`."""
    try:
        point = points[index]
    except IndexError:
        return ""
    if isinstance(point, Mapping):
        point = point.get("y")
    if point is None:
        return ""
    text = " – ".join(localize(p) for p in point) if isinstance(point, list | tuple) else localize(point)
    return f"{text} {suffix}" if suffix else str(text)


def chart(data: Any, options: Any = None) -> Chart:
    """`data` and `options` are what Chart.js expects, as JSON or as Python objects."""
    data, options = _load(data), _load(options)
    datasets = data.get("datasets") or ()
    # In django-unfold one dataset sets the suffix for the axis, so for all of them.
    suffix = next((dataset["suffixYAxis"] for dataset in datasets if dataset.get("suffixYAxis")), "")
    return Chart(
        json.dumps(data, cls=DjangoJSONEncoder),
        json.dumps(options, cls=DjangoJSONEncoder),
        [dataset.get("label") or "" for dataset in datasets],
        [
            [label, *(_cell(dataset.get("data") or (), index, suffix) for dataset in datasets)]
            for index, label in enumerate(data.get("labels") or ())
        ],
    )
