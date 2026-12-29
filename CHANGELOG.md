# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/), the versions follow
[Semantic Versioning](https://semver.org/). Only a major version changes what the
[public interface](https://github.com/Uno-Takashi/django-basecoat-admin/blob/main/specs/001-basecoat-admin-theme/contracts/public-api.md) promises.

## Unreleased

Security:

- A short text such as `1E+999999` in a range filter for numbers no longer keeps the server busy for minutes. Numbers have
  at most 100 digits there. A very long text in a colour or a length of the settings is read at once, too
- A text that a function in the settings returns is never imported, because it may come from the users of the site. Only a
  dotted path that is written into the settings itself is one

Actions and forms:

- With Django 6.1, the buttons next to Save keep the changes on forms that also have actions of Django
- An empty `dialog` asks before the action runs, too
- Fields for files in a group have a name for screen readers
- The login page and the colours are there for visitors when `LoginRequiredMiddleware` is on

Inlines:

- `min_num` and `max_num` count the rows on all pages of an inline, and equal rows keep their place between the pages
- Inlines with pages can be saved if their queryset is sliced or combined, or if a row has gone since
- The first new row of an ordered inline gets the default of the field. A new row after the largest number no longer fails
- Inlines without a foreign key show no rows for an object that is not saved yet

Lists:

- With `InfinitePaginator`, autocomplete fields come to an end, and the history has buttons for the previous and the next page
- Rows that may not be changed have no handle, and the others can still be moved
- Sliders work with very large numbers and for a `DecimalField` without a number of places
- A list works in templates that only know the tags of Django

Pages and components:

- The table of a chart knows every form of the points, and each axis has its unit
- The search works with entries that have no model, `ENVIRONMENT` with a translated text, and sizes with
  `USE_THOUSAND_SEPARATOR`
- A permission that has the name of a module is still a permission
- Login and password reset have their card for signed-in staff, too

System checks:

- `manage.py check` reports a look that no page could show, unknown keys inside a part of the settings, unknown icons of
  actions, two actions with the same address, and an unknown `ordering_field` of an inline. It also checks the settings of
  your own sites

## 1.0.2 (2026-12-28)

- An action with the permission `add` no longer fails on a row, on a form or next to Save
- A `TableSection` is left out for users who may not view the related objects. The class method `has_permission` of a
  section decides it for your own properties and templates
- Buttons next to Save are only shown to users who may change the object
- New rows of an inline go to the end for users who may only add
- The upper end of a slider with `STEP` is on a whole step. Before, an unmoved slider could leave out the largest value
- Autocomplete filters accept a number that the database cannot store. The page failed before
- After going back in the browser, the number beside a slider and the text of a dropdown with checkboxes match the fields
- The system checks report an action whose `url_path` is a page of Django, and unknown icons in `ACCOUNT`

## 1.0.1 (2026-12-28)

- A dark page is printed with dark text on white, also its charts. Filled buttons, badges and checked boxes are printed too
- In the contrast themes of a system ("forced colours"), the current entry of the menu, the current tab and the number of
  the current page can be told. The entries of the menu no longer look as if each one had the focus
- Light and Dark work in a browser that refuses to store the choice. It then lasts until the next page

## 1.0.0 (2026-12-26)

The first stable version. The settings, options, template tags and import paths stay as they are until 2.0. Coming from
0.1.1, there is nothing to change.

- The translations into eleven languages are reviewed as texts of a user interface
- "From" and "To" are translated separately for numbers and for dates

## 0.1.1 (2026-12-26)

The theme itself is the same as in 0.1.0.

- Tested on PyPy, and with the lowest versions that the package allows
- Tested in Firefox and in WebKit, the engine of Safari, besides Chromium
- The preview has moved to <https://django-basecoat-admin.u-not.app/>
- The releases on GitHub include the wheel and the source package

## 0.1.0 (2026-12-26)

The first version.

- Theme for all pages of the Django admin, on Basecoat 1.5.2, in eight styles, light and dark
- Django 5.2, 6.0 and 6.1, Python 3.10 to 3.15
- Settings for branding, colours, sidebar and tabs; command search
- Options for lists, forms and inlines; actions with permissions and dialogs; 23 filters; widgets
- Components and charts for own pages
- Arabic, Chinese (simplified and traditional), French, German, Italian, Japanese, Korean, Portuguese (Brazil), Russian and
  Spanish, besides English; right-to-left layout
- A preview of the example project as static pages
- Works with a Content Security Policy that allows only nonces
