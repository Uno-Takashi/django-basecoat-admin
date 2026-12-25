"""Settings may be constants, callables or dotted paths."""

import re
from dataclasses import dataclass
from typing import Any

from django.http import HttpRequest
from django.utils.module_loading import import_string

_DOTTED = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+\Z")


def load(value: Any) -> Any:
    """The object behind a dotted path; everything else as it is, also text that only looks like a path."""
    if isinstance(value, str) and _DOTTED.match(value):
        try:
            return import_string(value)
        except ImportError:
            return value
    return value


@dataclass(frozen=True, slots=True)
class RequestValues:
    """The `Values` port for one request. An exception raised by a callback is not hidden."""

    request: HttpRequest

    def resolve(self, value: Any, *args: Any) -> Any:
        target = load(value)
        return target(self.request, *args) if callable(target) else target

    def allows(self, permission: Any) -> bool:
        if permission is None:
            return True
        target = load(permission)
        if isinstance(target, str):
            # Not a callback: a permission name such as "shop.view_order".
            return self.request.user.has_perm(target)
        return bool(target(self.request) if callable(target) else target)
