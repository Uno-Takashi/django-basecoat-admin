"""Settings may be constants, callables or dotted paths."""

import re
from dataclasses import dataclass, replace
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
    # Only for what the settings themselves say. What a function returns may come from the users of the site.
    follows_paths: bool = True

    def resolve(self, value: Any, *args: Any) -> Any:
        target = self._target(value)
        return target(self.request, *args) if callable(target) else target

    def open(self, value: Any) -> tuple[Any, "RequestValues"]:
        if callable(self._target(value)):
            return self.resolve(value), replace(self, follows_paths=False)
        return self.resolve(value), self

    def allows(self, permission: Any) -> bool:
        if permission is None:
            return True
        target = self._target(permission)
        if callable(target):
            return bool(target(self.request))
        # The name of a permission such as "shop.view_order", even if there is a module with this name.
        return self.request.user.has_perm(permission) if isinstance(permission, str) else bool(permission)

    def _target(self, value: Any) -> Any:
        return load(value) if self.follows_paths else value
