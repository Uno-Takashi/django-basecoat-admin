"""Data for Chart.js, and the same numbers as a table for everybody who does not see the chart."""

import json
import math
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


def _finite(value: Any) -> Any:
    """JSON has no NaN and no infinity. Chart.js leaves a gap for null."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, Mapping):
        return {key: _finite(part) for key, part in value.items()}
    if isinstance(value, list | tuple):
        return [_finite(part) for part in value]
    return value


def _load(value: Any) -> Mapping[str, Any]:
    return _finite(json.loads(value) if isinstance(value, str) and value else value) or {}


def _text(point: Any, suffix: str) -> str:
    """One number, a range `[from, to]`, or the `y` of `{"x": ..., "y": ...}`."""
    if isinstance(point, Mapping):
        point = point.get("y")
    if point is None or (isinstance(point, list) and None in point):
        return ""
    text = " – ".join(localize(p) for p in point) if isinstance(point, list) else localize(point)
    return f"{text} {suffix}" if suffix else str(text)


def _rows(labels: list[Any], datasets: list[Mapping[str, Any]], suffix: str) -> list[list[Any]]:
    """A row for every label. Without labels the points name their own place."""
    lines = [dataset.get("data") or () for dataset in datasets]
    if labels:
        columns = [dict(enumerate(line)) for line in lines]
        places = enumerate(labels)
    else:
        columns = [{p["x"]: p for p in line if isinstance(p, Mapping) and "x" in p} for line in lines]
        places = ((x, x) for x in dict.fromkeys(x for column in columns for x in column))
    return [[label, *(_text(column.get(place), suffix) for column in columns)] for place, label in places]


def chart(data: Any, options: Any = None) -> Chart:
    """`data` and `options` are what Chart.js expects, as JSON or as Python objects."""
    data, options = _load(data), _load(options)
    datasets = data.get("datasets") or []
    # One dataset sets the suffix for the axis, so for all of them.
    suffix = next((dataset["suffixYAxis"] for dataset in datasets if dataset.get("suffixYAxis")), "")
    return Chart(
        json.dumps(data, cls=DjangoJSONEncoder),
        json.dumps(options, cls=DjangoJSONEncoder),
        [dataset.get("label") or "" for dataset in datasets],
        _rows(data.get("labels") or [], datasets, suffix),
    )
