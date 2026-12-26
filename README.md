# django-basecoat-admin

[![CI](https://github.com/Uno-Takashi/django-basecoat-admin/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Uno-Takashi/django-basecoat-admin/actions/workflows/ci.yml?query=branch%3Amain)
[![PyPI](https://img.shields.io/pypi/v/django-basecoat-admin)](https://pypi.org/project/django-basecoat-admin/)
[![Coverage](https://img.shields.io/endpoint?url=https://uno-takashi.github.io/django-basecoat-admin/coverage/badge.json)](https://uno-takashi.github.io/django-basecoat-admin/coverage/)

A theme for the Django admin, built on the CSS of [Basecoat](https://basecoatui.com/), with options for lists, filters,
forms, actions and dashboards.

**Works in Chrome, Firefox and Safari.** The browser tests run in the engines of all three.

![A list with labels, row actions and a menu](docs/images/list.png)

- **Nothing to rewrite.** Plain `admin.ModelAdmin` classes are themed as they are.
- **Django only.** No other Python dependency, and no Node.js in your project: the stylesheets are in the package.
- **Strict security policy.** No inline scripts, styles or event handlers. It works with a Content Security Policy that
  allows only nonces.
- **Twelve languages.** English, Arabic, Chinese (simplified and traditional), French, German, Italian, Japanese, Korean,
  Portuguese (Brazil), Russian and Spanish. Other languages show Django's own translations and a few English texts.
- **Tested versions.** Django 5.2, 6.0 and 6.1, with every Python that the release supports, from 3.10 to 3.15,
  and PyPy.

**[Look at the preview](https://uno-takashi.github.io/django-basecoat-admin/)**: the example project as static pages, in all
styles and languages, light and dark. Saving and running actions need a server, so they do nothing there.

## Installation

```bash
pip install django-basecoat-admin
```

Put it **before** `django.contrib.admin`:

```python
INSTALLED_APPS = [
    "basecoat_admin",
    "django.contrib.admin",
    # ...
]
```

That is all. For the options, change the base class where you need them:

```python
from django.contrib import admin

from basecoat_admin.admin import ModelAdmin
from basecoat_admin.decorators import display

from .models import Order


@admin.register(Order)
class OrderAdmin(ModelAdmin):
    list_display = ["number", "customer", "show_status"]
    warn_unsaved_form = True

    @display(description="Status", ordering="status", label={"paid": "success", "cancelled": "danger"})
    def show_status(self, order):
        return order.status, order.get_status_display()
```

And the look of the site in the settings:

```python
BASECOAT_ADMIN = {
    "SITE_HEADER": "Bookshop",
    "SITE_SYMBOL": "book-open-text",
    "STYLE": "nova",
    "THEME_ACCENT": "indigo",
}
```

## What is in it

| | |
|---|---|
| **Site** | Eight Basecoat styles, light and dark, accent and base colours, own logo, sidebar with groups, badges and permissions, tabs, language menu, environment label |
| **Search** | A command menu (Ctrl+K or ⌘K) for pages, records and own results |
| **Lists** | Labels, two-line cells, menus in cells, content below a row, ordering by dragging, a paginator that does not count |
| **Filters** | 23 filters with form fields: text, checkboxes, dropdowns, autocomplete, numbers, sliders, dates |
| **Actions** | Above a list, on rows, on a form and next to Save, with permissions, menus and dialogs with forms |
| **Forms** | Tabs, conditional fields, compact layout, a warning about unsaved changes, widgets |
| **Inlines** | Tabs, folding, ordering, pages, a counter, inlines without a foreign key |
| **Own pages** | Cards, tables, charts, progress bars and more as template components |

![The first page with cards and charts](docs/images/dashboard.png)

![A form with tabs and inlines, in dark mode](docs/images/form-dark.png)

## Documentation

- [Installation](docs/installation.md): own admin sites, security policy
- [Settings](docs/settings.md): everything in `BASECOAT_ADMIN`
- [Lists and filters](docs/lists.md)
- [Actions](docs/actions.md)
- [Forms, inlines and widgets](docs/forms.md)
- [Components and own pages](docs/components.md)
- [Limits](docs/limits.md): what is not included
- [Development](docs/development.md): the Dev Container, tests, architecture
- [Changelog](CHANGELOG.md)

## Licence

MIT. Parts of Basecoat, Tailwind CSS, Lucide and Chart.js are included; see
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). This project is not connected with Basecoat.
