"""Data for Chart.js, and the same numbers as a table for everybody who does not see the chart."""

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from numbers import Number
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
    """One number, or a range `[from, to]`."""
    if point is None or (isinstance(point, list) and None in point):
        return ""
    text = " – ".join(localize(p) for p in point) if isinstance(point, list) else localize(point)
    return f"{text} {suffix}" if suffix else str(text)


def _named(point: Mapping[str, Any], path: str) -> Any:
    """`"price.net"` leads into a point that has parts."""
    value: Any = point
    for name in path.split("."):
        value = value.get(name) if isinstance(value, Mapping) else None
    return value


def _points(dataset: Mapping[str, Any], options: Mapping[str, Any]) -> list[tuple[Any, Any]]:
    """The place and the value of each point. A value alone has no place of its own."""
    data = dataset.get("data") or ()
    if isinstance(data, Mapping):
        return list(data.items())
    keys = dataset.get("parsing") or options.get("parsing") or {}
    axes = [keys.get("xAxisKey", "x"), keys.get("yAxisKey", "y")]
    place, value = reversed(axes) if options.get("indexAxis") == "y" else axes
    return [
        (_named(point, place), _named(point, value)) if isinstance(point, Mapping) else (None, point)
        for point in data
    ]


def _units(datasets: list[Mapping[str, Any]], options: Mapping[str, Any]) -> list[str]:
    """One dataset sets the unit of an axis, so of all that belong to it."""
    key = "xAxisID" if options.get("indexAxis") == "y" else "yAxisID"
    axes = [dataset.get(key) or key[0] for dataset in datasets]
    units = {
        axis: dataset["suffixYAxis"]
        for axis, dataset in reversed(list(zip(axes, datasets, strict=True)))
        if dataset.get("suffixYAxis")
    }
    return [units.get(axis, "") for axis in axes]


def _rows(
    labels: list[Any], datasets: list[Mapping[str, Any]], options: Mapping[str, Any]
) -> list[list[Any]]:
    """A row for every label. Without labels the points name their own place."""
    lines = [_points(dataset, options) for dataset in datasets]
    places = list(dict.fromkeys(place for line in lines for place, _ in line if place is not None))
    labels = list(labels) or places
    rows = {str(label): index for index, label in reversed(list(enumerate(labels)))}
    for place in places:
        # Chart.js adds a label for a new place. A number that is no label counts as none.
        if str(place) not in rows and not isinstance(place, Number):
            rows[str(place)] = len(labels)
            labels.append(place)
    columns = [
        {
            index if place is None else rows.get(str(place), index): value
            for index, (place, value) in enumerate(line)
        }
        for line in lines
    ]
    units = _units(datasets, options)
    return [
        [
            " ".join(map(str, label)) if isinstance(label, list) else label,
            *(_text(column.get(index), unit) for column, unit in zip(columns, units, strict=True)),
        ]
        for index, label in enumerate(labels)
    ]


def chart(data: Any, options: Any = None) -> Chart:
    """`data` and `options` are what Chart.js expects, as JSON or as Python objects."""
    data, options = _load(data), _load(options)
    datasets = data.get("datasets") or []
    if data.get("labels"):  # Chart.js has no place for null.
        data = {**data, "labels": ["None" if label is None else label for label in data["labels"]]}
    return Chart(
        json.dumps(data, cls=DjangoJSONEncoder),
        json.dumps(options, cls=DjangoJSONEncoder),
        [dataset.get("label") or "" for dataset in datasets],
        _rows(data.get("labels") or [], datasets, options),
    )
