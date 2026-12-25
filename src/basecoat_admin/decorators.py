from collections.abc import Callable, Iterable, Mapping
from typing import Any

from .domain.actions import ActionVariant


def action(
    function: Callable | None = None,
    *,
    permissions: Iterable[str] | None = None,
    description: Any = None,
    url_path: str | None = None,
    attrs: Mapping[str, Any] | None = None,
    icon: str | None = None,
    variant: ActionVariant | str | None = ActionVariant.DEFAULT,
    dialog: Mapping[str, Any] | None = None,
    extra_options: Mapping[str, Any] | None = None,
    post: bool = False,
) -> Callable:
    """Describe an action. It also works for Django's own `actions`.

    `permissions` are names of `has_<name>_permission` methods or full permission names (`"shop.refund"`).
    They are checked when the action is shown and again when it is called. With `post=True` the button sends a
    protected form instead of following a link; use it for everything that changes data and has no dialog.
    """

    variant = ActionVariant(variant or ActionVariant.DEFAULT)

    def decorator(func: Callable) -> Callable:
        if permissions is not None:
            func.allowed_permissions = list(permissions)
        if description is not None:
            func.short_description = description
        if url_path is not None:
            func.url_path = url_path
        func.attrs = dict(attrs or {})
        func.icon = icon
        func.variant = variant
        func.dialog = dict(dialog) if dialog is not None else None
        func.extra_options = dict(extra_options or {})
        func.post = post
        return func

    return decorator if function is None else decorator(function)
