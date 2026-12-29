from collections.abc import Callable, Iterable, Mapping
from functools import wraps
from typing import Any

from django.template.loader import render_to_string
from django.utils.html import format_html

from .domain.actions import ActionVariant
from .domain.labels import label_tone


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
    """Describe an action. It also works for Django's own `actions`, which know only the names of methods.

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


def _label(value: Any, label: Any) -> str:
    text = value
    if isinstance(value, tuple | list):
        value, text = value
    return render_to_string(
        "basecoat_admin/helpers/display_label.html", {"text": text, "tone": label_tone(value, label)}
    )


def _header(value: Any, _option: Any) -> str:
    """`[title, subtitle, initials, image]`, of which only the title is needed.

    The image is `{"path": ..., "squared": ..., "borderless": ...}` and replaces the initials.
    """
    title, subtitle, *extras = [*value, None]
    image = next((extra for extra in extras if isinstance(extra, Mapping) and extra.get("path")), None)
    initials = next((extra for extra in extras if extra and not isinstance(extra, Mapping)), None)
    context = {"title": title, "subtitle": subtitle, "initials": initials, "image": image}
    return render_to_string("basecoat_admin/helpers/display_header.html", context)


def _dropdown(value: Any, _option: Any) -> str:
    """`{"title": ..., "items": [{"title": ..., "link": ...}]}`, or `"content"` instead of the items."""
    return render_to_string("basecoat_admin/helpers/display_dropdown.html", {"dropdown": value})


def _image(value: Any, _option: Any) -> str | None:
    """The address or the value of an image field, which may have no file."""
    if not value:
        return None
    url = getattr(value, "url", value)
    return render_to_string("basecoat_admin/helpers/display_image.html", {"url": url})


def _as_it_is(value: Any, _option: Any) -> Any:
    return value


def _with_look(
    func: Callable[..., Any], render: Callable[[Any, Any], Any], option: Any, wrapper_class: str | None
) -> Callable[..., Any]:
    """The function with its results as HTML. Nothing stays nothing, so Django shows the empty value."""

    @wraps(func)
    def result(*args: Any, **kwargs: Any) -> Any:
        value = func(*args, **kwargs)
        html = None if value is None or value == "" else render(value, option)
        if html is None or not wrapper_class:
            return html
        return format_html('<div class="{}">{}</div>', wrapper_class, html)

    return result


def display(
    function: Callable[..., Any] | None = None,
    *,
    boolean: bool | None = None,
    image: bool | None = None,
    ordering: Any = None,
    description: Any = None,
    empty_value: str | None = None,
    dropdown: bool | None = None,
    label: Any = None,
    header: bool | None = None,
    wrapper_class: str | None = None,
) -> Callable:
    """Django's `display` with richer cells, for lists and for read-only fields.

    `label` shows a badge: `True`, a tone for all values, or a mapping of values to tones. `header` shows two
    lines with initials or a picture, `dropdown` opens more content, `image` shows a picture by its address.
    """
    if boolean is not None and empty_value is not None:
        raise ValueError(
            "The boolean and empty_value arguments to the @display decorator are mutually exclusive."
        )
    looks = [
        (render, option)
        for render, option in ((_label, label), (_header, header), (_dropdown, dropdown), (_image, image))
        if option
    ]
    if len(looks) > 1:
        raise ValueError("Use only one of label, header, dropdown and image.")

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        [(render, option)] = looks or [(_as_it_is, None)]
        result = _with_look(func, render, option, wrapper_class) if looks or wrapper_class else func
        if boolean is not None:
            result.boolean = boolean
        if ordering is not None:
            result.admin_order_field = ordering
        if description is not None:
            result.short_description = description
        if empty_value is not None:
            result.empty_value_display = empty_value
        return result

    return decorator if function is None else decorator(function)
