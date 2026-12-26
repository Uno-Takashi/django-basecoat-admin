# Installation

## Requirements

| Django | Python |
|---|---|
| 5.2 | 3.10, 3.11, 3.12, 3.13, 3.14, PyPy 3.11 |
| 6.0 | 3.12, 3.13, 3.14 |
| 6.1 | 3.12, 3.13, 3.14, 3.15 |

Django is the only dependency. The package is pure Python and is tested on Linux.

The styles use CSS nesting, `:has()`, `color-mix()` and cascade layers. That means about Chrome 120, Safari 17.2,
Firefox 128 or newer. The browser tests run in the current Chromium, Firefox and WebKit, the engine of Safari.

## Set up

`basecoat_admin` has to stand before `django.contrib.admin`, because Django uses the first template it finds.

```python
INSTALLED_APPS = [
    "basecoat_admin",
    "django.contrib.admin",
    "django.contrib.auth",
    # ...
]
```

Run `manage.py check` afterwards. It reports a wrong order, unknown settings, unknown icons and mistakes in options.

For production, `manage.py collectstatic` collects the stylesheets and scripts as usual.

## With an own admin site

The theme replaces Django's default admin site, unless the project has chosen its own. To keep several sites, or to choose
yourself, use the other app configuration and the class `BasecoatAdminSite`:

```python
INSTALLED_APPS = [
    "basecoat_admin.apps.BasicAppConfig",
    "django.contrib.admin",
    # ...
]
```

```python
from basecoat_admin.sites import BasecoatAdminSite


class BackOffice(BasecoatAdminSite):
    settings_name = "BACK_OFFICE_ADMIN"


back_office = BackOffice(name="back_office")
```

`settings_name` is the name of the setting that this site reads instead of `BASECOAT_ADMIN`.

## Content Security Policy

No page contains inline scripts, inline styles or event handlers. Every script and stylesheet has the nonce of the
request, if there is one. With Django 6.0 or newer:

```python
from django.utils.csp import CSP

MIDDLEWARE = [
    # ...
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
]
SECURE_CSP = {
    "default-src": [CSP.SELF],
    "script-src": [CSP.NONCE],
    "style-src": [CSP.NONCE],
}
```

Add `django.template.context_processors.csp` to the context processors. On Django 5.2 the package
[django-csp](https://django-csp.readthedocs.io/) does the same; its `request.csp_nonce` is used.

In own templates, use `{% nonce %}` for tags and `{% media_with_nonce form.media %}` for the media of a form:

```django
{% load static basecoat_admin %}
<script src="{% static 'shop/report.js' %}" {% nonce %}></script>
{% media_with_nonce form.media %}
```
