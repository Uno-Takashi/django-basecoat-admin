# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/), the versions follow
[Semantic Versioning](https://semver.org/). Only a major version changes what the
[public interface](https://github.com/Uno-Takashi/django-basecoat-admin/blob/main/specs/001-basecoat-admin-theme/contracts/public-api.md) promises.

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
