"""`{% load basecoat_admin %}`"""

import json
from collections.abc import Iterable, Mapping
from typing import Any

from django import template
from django.conf import settings
from django.contrib.admin.templatetags.admin_modify import submit_row
from django.contrib.admin.views.main import PAGE_VAR
from django.forms import BoundField, CheckboxInput, Media
from django.template.loader import select_template
from django.urls import NoReverseMatch, reverse
from django.utils.html import conditional_escape, format_html_join
from django.utils.module_loading import import_string
from django.utils.safestring import SafeString, mark_safe
from django.utils.text import capfirst
from django.utils.translation import get_language_info

from .. import compat
from ..adapters.charts import Chart, chart
from ..adapters.icons import render_icon
from ..adapters.inlines import InlineExtras, inline_extras
from ..adapters.listing import list_extras, query_pairs
from ..adapters.nodes import do_capture, do_component
from ..adapters.settings import SETTINGS_NAME, get_config
from ..adapters.styling import name_widget, style_widget
from ..adapters.theme import request_theme
from ..adapters.values import RequestValues
from ..domain.conditions import parse_condition
from ..domain.labels import button_variant, tone
from ..domain.progress import Part, progress_parts
from ..domain.theme import DEFAULT_STYLE, css_version, render_css

register = template.Library()


# Public tags


@register.simple_tag
def icon(name: Any, css_class: str = "") -> SafeString:
    """A Lucide icon by name; names of Material Symbols work too."""
    return render_icon(name, css_class)


@register.simple_tag(takes_context=True)
def nonce(context: template.Context) -> str:
    """`nonce="..."` when the project uses a Content Security Policy with nonces, otherwise nothing."""
    return compat.nonce_attr(context)


@register.simple_tag(takes_context=True)
def media_with_nonce(context: template.Context, media: Media | str) -> SafeString:
    """A form's media with the nonce on every tag."""
    return compat.render_media(context, media)


@register.inclusion_tag("basecoat_admin/helpers/tabs.html", takes_context=True)
def tab_list(context: template.Context, page: str) -> dict[str, Any]:
    """The tabs from `TABS` whose `page` is this name, for own pages."""
    groups = context.get("tab_groups") or ()
    return {"tabs": next((group.items for group in groups if group.page == page), ())}


@register.inclusion_tag("basecoat_admin/helpers/tabs.html", takes_context=True)
def model_tabs(context: template.Context, opts: Any, *, detail: bool = False) -> dict[str, Any]:
    """The tabs from `TABS` for a model's list, or for its forms."""
    if context.get("is_popup"):
        return {"tabs": ()}
    option = "detail_models" if detail else "models"
    groups = context.get("tab_groups") or ()
    return {"tabs": next((group.items for group in groups if opts.label_lower in getattr(group, option)), ())}


register.tag("component", do_component)
register.tag("capture", do_capture)


# Components

register.filter("button_variant", button_variant)
register.filter("tone", tone)


@register.simple_tag
def chart_data(data: Any, options: Any = None) -> Chart:
    return chart(data, options)


@register.filter
def parts(items: Any) -> list[Part]:
    """The items of a progress bar with their places."""
    return progress_parts(items or ())


# Page frame


@register.simple_tag(takes_context=True)
def basecoat_setup(context: template.Context) -> dict[str, Any]:
    """Style and colours of the page.

    They are also needed where no admin site prepares the context: password reset pages, error pages and a
    project's own `AdminSite` that is not a `BasecoatAdminSite`.
    """
    request = context.get("request")
    if "basecoat_style" in context:
        style, version, theme = (
            context[name] for name in ("basecoat_style", "basecoat_theme_version", "theme")
        )
    else:
        config = get_config()
        style, version, theme = config["STYLE"], None, None
        if request is not None:
            values = RequestValues(request)
            theme = values.resolve(config["THEME"])
            css = render_css(request_theme(SETTINGS_NAME, values))
            version = css_version(css) if css else None
    colors_url = None
    if version:
        try:
            address = reverse("admin:basecoat_theme", current_app=getattr(request, "current_app", None))
            colors_url = f"{address}?v={version}"
        except NoReverseMatch:
            pass
    return {
        "stylesheet": f"basecoat_admin/css/{style or DEFAULT_STYLE}.css",
        "colors_url": colors_url,
        "theme": theme,
    }


@register.simple_tag
def attributes(attrs: Mapping[str, Any] | None) -> SafeString:
    """Extra HTML attributes from the settings or an action. `True` gives an attribute without a value."""
    given = (
        (name, value) for name, value in (attrs or {}).items() if value is not None and value is not False
    )
    return format_html_join("", ' {}="{}"', ((name, "" if value is True else value) for name, value in given))


_MESSAGES = {
    "success": ("success", "circle-check"),
    "warning": ("warning", "triangle-alert"),
    "error": ("destructive", "circle-alert"),
}


@register.filter
def message_tone(level: str) -> str:
    return _MESSAGES.get(level, ("info", ""))[0]


@register.filter
def message_icon(level: str) -> str:
    return _MESSAGES.get(level, ("", "info"))[1]


@register.filter
def language_choices(
    languages: Iterable[Mapping[str, str]] | None, flags: Mapping[str, str]
) -> list[tuple[str, str, str]]:
    """Code, name in its own language and flag. Without a list from the settings, `LANGUAGES` is used."""
    result = []
    for entry in languages or [{"code": code, "name": name} for code, name in settings.LANGUAGES]:
        code = entry["code"]
        try:
            name = entry.get("name_local") or get_language_info(code)["name_local"]
        except KeyError:
            name = entry.get("name", code)
        result.append((code, name, flags.get(code, "")))
    return result


@register.filter
def object_text(value: Any) -> str:
    """An object's text, or a placeholder if it is empty."""
    return compat.object_display(value)


@register.simple_tag
def django_text(*messages: str, **values: Any) -> SafeString:
    """A text of Django that is worded differently in its versions, with `%(name)s` for the values."""
    text = compat.django_text(*messages)
    if values:
        text %= {name: conditional_escape(value) for name, value in values.items()}
    return mark_safe(text)  # noqa: S308 (the texts come from templates and catalogues, like `blocktranslate`)


@register.simple_tag(takes_context=True)
def nested_list(context: template.Context, items: Any) -> SafeString:
    """Objects and what depends on them, shortened by `delete_confirmation_max_display` of Django 6.1."""
    return compat.nested_list(items, context.get("delete_confirmation_max_display"))


# Lists


@register.simple_tag(takes_context=True)
def prepare_list(context: template.Context, cl: Any) -> str:
    """Styles the fields of `list_editable` and hands over what the rows need.

    Django's `result_list` renders its template with a context of its own, which holds little more than `cl`.
    """
    cl.basecoat = list_extras(cl, context.get("request"), context.get("actions_row") or ())
    if cl.formset:
        for form in cl.formset.forms:
            for field in form:
                styled_cell(field)
    return ""


register.filter(query_pairs)


@register.simple_tag
def list_media(cl: Any, media: Media) -> Media:
    """The scripts and styles of a list, with those of its filters."""
    return sum((spec.media for spec in cl.filter_specs if hasattr(spec, "media")), media)


@register.inclusion_tag("basecoat_admin/helpers/row_actions.html")
def row_actions(cl: Any, index: int) -> dict[str, Any]:
    """The actions of the row with this index: some as buttons, the others in a menu."""
    obj = cl.result_list[index]
    actions = cl.model_admin.row_action_links(cl.basecoat.row_actions, obj)
    return {
        "buttons": [action for action in actions if not action.in_menu],
        "items": [action for action in actions if action.in_menu],
        "row": index,
        "object": obj,
    }


@register.simple_tag
def page_url(cl: Any, number: int) -> str:
    return cl.get_query_string({PAGE_VAR: number})


@register.inclusion_tag("basecoat_admin/helpers/row_tools.html")
def row_tools(cl: Any, index: int) -> dict[str, Any]:
    """The handle to move a row and the button that opens its sections."""
    return {"cl": cl, "row": index, "object": cl.result_list[index]}


@register.inclusion_tag("basecoat_admin/helpers/row_sections.html")
def row_sections(cl: Any, index: int) -> dict[str, Any]:
    extras, obj = cl.basecoat, cl.result_list[index]
    return {
        "row": index,
        "css_class": getattr(cl.model_admin, "list_sections_classes", ""),
        "sections": [mark_safe(section(extras.request, obj).render()) for section in extras.sections],  # noqa: S308
    }


@register.filter
def in_hidden_column(html: Any, cl: Any) -> bool:
    return cl.basecoat.hides(html)


@register.simple_tag
def list_cell(cl: Any, html: Any) -> SafeString:
    """A cell of Django's `result_list`, which is finished HTML."""
    html = styled_checkbox(html)
    if cl.basecoat.hides(html):
        return mark_safe(html.replace(" ", " hidden ", 1))  # noqa: S308
    return html


_CHECKBOXES = (
    ('id="action-toggle"', 'id="action-toggle" class="input"'),
    ('class="action-select"', 'class="action-select input"'),
)


@register.filter
def styled_checkbox(html: str) -> str:
    """Django writes the checkboxes of the actions as finished HTML, so the class is added to that."""
    if not isinstance(html, SafeString):
        return html
    for plain, with_class in _CHECKBOXES:
        if plain in html:
            return mark_safe(html.replace(plain, with_class, 1))  # noqa: S308
    return html


# Forms


@register.simple_tag(takes_context=True)
def change_form_actions(context: template.Context) -> SafeString:
    """The menu of actions above a form, a feature of Django 6.1. Its own tag only exists there."""
    opts = context["opts"]
    found = select_template(
        [
            f"admin/{opts.app_label}/{opts.model_name}/change_form_actions.html",
            f"admin/{opts.app_label}/change_form_actions.html",
            "admin/change_form_actions.html",
        ]
    )
    return found.render(context.flatten())


@register.simple_tag(takes_context=True)
def default_submit_name(context: template.Context) -> str:
    """Name of the first save button that the form shows."""
    shown = submit_row(context)
    names = {"show_save": "_save", "show_save_and_continue": "_continue"}
    return next((name for flag, name in names.items() if shown.get(flag)), "")


# Form fields


@register.filter
def styled(field: BoundField) -> BoundField:
    """The field with Basecoat's classes on its widget."""
    style_widget(field.field.widget)
    if bind := getattr(field.field.widget, "bind", None):
        bind(field)
    if field.errors:
        field.field.widget.attrs.setdefault("aria-invalid", "true")
    return field


@register.filter
def styled_cell(field: BoundField) -> BoundField:
    """The same for a field in a table, which has no label of its own."""
    name_widget(field.field.widget, capfirst(field.label))
    return styled(field)


@register.simple_tag
def form_attributes(adminform: Any) -> SafeString:
    """The options of the model admin that the styles and the script of the form need."""
    model_admin = adminform.model_admin
    attributes = []
    if getattr(model_admin, "compressed_fields", False):
        attributes.append(("data-compressed", ""))
    if getattr(model_admin, "warn_unsaved_form", False):
        attributes.append(("data-warn-unsaved", ""))
    if conditions := getattr(model_admin, "conditional_fields", None):
        parsed = {name: parse_condition(expression) for name, expression in conditions.items()}
        attributes.append(("data-conditions", json.dumps(parsed)))
    return format_html_join("", ' {}="{}"', attributes)


@register.simple_tag
def fieldset_groups(adminform: Any) -> list[dict[str, Any]]:
    """The fieldsets in their order. Those with the class `tab` stand together, where the first one is."""
    groups: list[dict[str, Any]] = []
    tabs: list[dict[str, Any]] = []
    for index, fieldset in enumerate(adminform):
        if "tab" not in fieldset.classes.split():
            groups.append({"fieldset": fieldset, "index": index})
            continue
        if not tabs:
            groups.append({"tabs": tabs})
        has_errors = any(line.errors() for line in fieldset)
        tabs.append({"fieldset": fieldset, "index": index, "has_errors": has_errors, "is_open": False})
    if tabs:
        next((tab for tab in tabs if tab["has_errors"]), tabs[0])["is_open"] = True
    return groups


@register.simple_tag
def inline_options(inline_admin_formset: Any) -> InlineExtras:
    """The options of the theme's own inlines, with the usual values for Django's."""
    return inline_extras(inline_admin_formset)


@register.simple_tag(takes_context=True)
def form_tabs(context: template.Context) -> list[dict[str, Any]]:
    """The tabs of a form that has inlines with `tab = True`: first the form itself, then these inlines.

    `inline_admin_formsets` keeps the other inlines, so a template that extends the block still works.
    """
    formsets = [(formset, inline_extras(formset)) for formset in context.get("inline_admin_formsets") or ()]
    if not any(extras.is_tab for _, extras in formsets):
        return []
    context["inline_admin_formsets"] = [formset for formset, extras in formsets if not extras.is_tab]
    has_errors = bool(context["adminform"].errors) or any(
        extras.has_errors for _, extras in formsets if not extras.is_tab
    )
    tabs = [{"id": "form-tab", "formset": None, "extras": None, "has_errors": has_errors}]
    tabs += [
        {"id": extras.anchor, "formset": formset, "extras": extras, "has_errors": extras.has_errors}
        for formset, extras in formsets
        if extras.is_tab
    ]
    open_tab = next((tab for tab in tabs if tab["has_errors"]), tabs[0])
    return [{**tab, "is_open": tab is open_tab} for tab in tabs]


@register.simple_tag
def readonly_contents(field: Any) -> Any:
    """The text of a read-only field, after the function from `readonly_preprocess_fields`."""
    contents = field.contents()
    functions = getattr(field.model_admin, "readonly_preprocess_fields", None) or {}
    if function := functions.get(field.field["name"]):
        contents = (import_string(function) if isinstance(function, str) else function)(contents)
    return contents


@register.filter
def is_checkbox(field: BoundField) -> bool:
    return isinstance(field.field.widget, CheckboxInput)
