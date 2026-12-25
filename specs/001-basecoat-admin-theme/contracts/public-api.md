# Contract: Public API

Anything not listed here is internal and may change.

## Installation

`"basecoat_admin"` before `"django.contrib.admin"` in `INSTALLED_APPS`. It replaces the default admin site, so existing
`@admin.register(...)` code is unchanged. `"basecoat_admin.apps.BasicAppConfig"` provides the templates without replacing the site;
use it with an own subclass of `basecoat_admin.sites.BasecoatAdminSite`.

## Settings: `BASECOAT_ADMIN`

Keys: `SITE_TITLE`, `SITE_HEADER`, `SITE_SUBHEADER`, `SITE_VERSION`, `SITE_DROPDOWN`, `SITE_URL`,
`SITE_VIEWS`, `SITE_ICON`, `SITE_SYMBOL`, `SITE_LOGO`, `SITE_FAVICONS`, `THEME`, `THEME_ACCENT`, `THEME_BASE`, `COLORS`,
`BORDER_RADIUS`, `SHOW_HISTORY`, `SHOW_VIEW_ON_SITE`, `SHOW_LANGUAGES`, `SHOW_BACK_BUTTON`, `LANGUAGES`,
`LANGUAGE_FLAGS`, `ENVIRONMENT`, `ENVIRONMENT_TITLE_PREFIX`, `GLOBAL_CALLBACK`, `DASHBOARD_CALLBACK`, `STYLES`,
`SCRIPTS`, `ACCOUNT`, `COMMAND`, `SIDEBAR`, `TABS`, `LOGIN`, `STYLE` (Basecoat style pack: `vega`, `nova`, `maia`, `lyra`, `mira`, `luma`, `sera`, `rhea`) and `TOKENS`
(`{"light": {...}, "dark": {...}}`, Basecoat tokens by name).

An unknown key is reported by `manage.py check`.

## Python

| Module | Names |
|---|---|
| `basecoat_admin.admin` | `ModelAdmin`, `TabularInline`, `StackedInline`, `GenericTabularInline`, `GenericStackedInline` |
| `basecoat_admin.sites` | `BasecoatAdminSite` |
| `basecoat_admin.decorators` | `action`, `display` |
| `basecoat_admin.enums` | `ActionVariant` |
| `basecoat_admin.forms` | `BaseDialogForm`, `AuthenticationForm` |
| `basecoat_admin.dataclasses` | `SearchResult`, for `COMMAND["search_callback"]` |
| `basecoat_admin.sections` | `TableSection`, `TemplateSection` |
| `basecoat_admin.paginator` | `InfinitePaginator` |
| `basecoat_admin.components` | `BaseComponent`, `register_component` |
| `basecoat_admin.views` | `ModelAdminViewMixin` |
| `basecoat_admin.widgets` | `BooleanSwitchWidget`, `AdminColorInputWidget`, `AdminExpandableTextareaWidget`, `AdminRadioCardsWidget`, `AdminTextInputWidget`, `AdminPrefixSuffixInputWidget` |
| `basecoat_admin.contrib.forms.widgets` | `ArrayWidget` (with `as_json=True` for a list in a `JSONField`) |
| `basecoat_admin.contrib.filters.admin` | the filters with form fields |
| `basecoat_admin.contrib.inlines.admin` | `NonrelatedTabularInline`, `NonrelatedStackedInline` |

`ModelAdmin` options: `actions_list`, `actions_row`, `actions_detail`, `actions_submit_line`,
`actions_list_hide_default`, `actions_detail_hide_default`, `custom_urls`, `ordering_field`, `hide_ordering_field`,
`list_filter_sheet`, `list_fullwidth`, `list_sections`, `list_sections_classes`,
`list_before_template`, `list_after_template`, `change_form_before_template`, `change_form_after_template`,
`change_form_outer_before_template`, `change_form_outer_after_template`, `compressed_fields`, `conditional_fields`,
`readonly_preprocess_fields`, `warn_unsaved_form`, `show_add_link`.

Inline options: `tab`, `collapsible`, `ordering_field`, `hide_ordering_field`, `per_page`, `show_count`, `show_title`,
`readonly_preprocess_fields`.

## Templates

`{% load basecoat_admin %}`: `icon`, `component` ... `endcomponent`, `capture` ... `endcapture`, `nonce`, `media_with_nonce`,
`tab_list`, and the filter `styled` for form fields.

Components in `basecoat_admin/components/`: `button`, `card`, `chart/bar`, `chart/line`, `container`, `flex`, `icon`,
`link`, `navigation`, `progress`, `separator`, `table`, `text`, `title`, `tracker`.

Block names of Django's admin templates are kept.
