"""`{% load basecoat_admin %}`"""

from collections.abc import Iterable, Mapping
from typing import Any

from django import template
from django.conf import settings
from django.contrib.admin.templatetags.admin_modify import submit_row
from django.contrib.admin.views.main import PAGE_VAR
from django.forms import BoundField, CheckboxInput, FileInput, Media
from django.template.loader import select_template
from django.utils.html import conditional_escape, format_html_join
from django.utils.module_loading import import_string
from django.utils.safestring import SafeString, mark_safe
from django.utils.text import capfirst
from django.utils.translation import get_language_info

from .. import compat
from ..adapters.charts import chart
from ..adapters.forms import fieldset_groups, form_options, form_tabs
from ..adapters.icons import render_icon
from ..adapters.inlines import inline_extras
from ..adapters.listing import list_extras, query_pairs
from ..adapters.nodes import do_capture, do_component
from ..adapters.styling import name_widget, style_checkbox, style_widget
from ..adapters.theme import look_without_site, theme_url
from ..domain.labels import button_variant, tone
from ..domain.progress import Part, progress_parts
from ..domain.theme import DEFAULT_STYLE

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


register.simple_tag(chart, name="chart_data")


@register.filter
def parts(items: Any) -> list[Part]:
    """The items of a progress bar with their places."""
    return progress_parts(items or ())


# Page frame


@register.simple_tag(takes_context=True)
def basecoat_setup(context: template.Context) -> dict[str, Any]:
    """Style and colours of the page, also where no `BasecoatAdminSite` has prepared the context."""
    request = context.get("request")
    look = context if "basecoat_style" in context else look_without_site(request)
    return {
        "stylesheet": f"basecoat_admin/css/{look['basecoat_style'] or DEFAULT_STYLE}.css",
        "colors_url": theme_url(request, look["basecoat_theme_version"]),
        "theme": look["theme"],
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
    # Since Django 6.1 the row of an object that the user may not change has no fields.
    movable = cl.basecoat.draggable and cl.basecoat.ordering_field in cl.formset.forms[index].fields
    return {"cl": cl, "row": index, "object": cl.result_list[index], "movable": movable}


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
    """Templates of other apps show a list without `prepare_list`."""
    return hasattr(cl, "basecoat") and cl.basecoat.hides(html)


@register.simple_tag
def list_cell(cl: Any, html: Any) -> SafeString:
    """A cell of Django's `result_list`, which is finished HTML."""
    html = style_checkbox(html)
    if in_hidden_column(html, cl):
        return mark_safe(html.replace(" ", " hidden ", 1))  # noqa: S308
    return html


register.filter("styled_checkbox", style_checkbox)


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
    if isinstance(field.field.widget, FileInput) and field.use_fieldset:
        name_widget(field.field.widget, capfirst(field.label))  # A legend names the group, not the field.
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
    return attributes(form_options(adminform.model_admin))


register.simple_tag(fieldset_groups)


register.simple_tag(inline_extras, name="inline_options")


@register.simple_tag(takes_context=True, name="form_tabs")
def prepare_form_tabs(context: template.Context) -> list[dict[str, Any]]:
    """The form and its inlines with `tab = True` as tabs.

    `inline_admin_formsets` keeps the other inlines, so a template that extends the block still works.
    """
    adminform = context.get("adminform")
    tabs, in_form = form_tabs(
        bool(adminform and adminform.errors), context.get("inline_admin_formsets") or ()
    )
    if tabs:
        context["inline_admin_formsets"] = in_form
    return tabs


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
