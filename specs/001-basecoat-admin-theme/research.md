# Research: Basecoat theme for the Django admin

Facts were read from the released packages on 2026-12-25: Django 5.2.9 and 6.1.4,
basecoat-css 1.5.2.

## R1. Clean Architecture for an admin theme

**Decision**: yes, in a light form. Three layers with an enforced direction, and a Django edge that stays idiomatic.

**Rationale**: an admin theme is mostly templates and CSS, and `ModelAdmin` *is* the framework: hiding it behind
interfaces would add code without a second implementation ever existing. But the parts that go wrong in themes are pure
rules: which navigation item is current, what a user may see, how a colour scale becomes tokens, how actions are
grouped. Those have no reason to know Django, and are quick to test in isolation.

**Alternatives considered**: full ports and adapters around the ORM, forms and templates (rejected: a large surface that
only mirrors Django); no layers (rejected: settings, permissions, URL matching and search would end up in the admin
site, and each rule would need a request to be tested).

## R2. Which versions

**Decision**: Django 5.2, 6.0, 6.1; Python 3.10 to 3.15 and PyPy 3.11; Linux, macOS and Windows. No upper limits.

**Rationale**: every Python that these releases support themselves: 5.2 from 3.10, the others from 3.12. 5.2 is the only
older release with security support. An upper limit in a library keeps projects from updating, and the resolver would
choose an old version of the package instead of reporting the conflict.

## R3. What changed in the admin between 5.2 and 6.1

| Change | Consequence |
|---|---|
| `{% csp_nonce_attr %}` is built in, `Media.render(attrs=...)` exists | Our own `{% nonce %}` and `{% media_with_nonce %}` tags, the same on every version |
| `InclusionAdminNode` takes a new first argument | We do not subclass it |
| Actions on the change form (`{% change_form_admin_actions %}`) | Rendered when the view supplies `action_form` |
| `admin_filters` (`to_object_display_value`, `truncated_unordered_list`) | Equivalents in our tag library |
| Breadcrumbs became `<ol>`, `coltype` and the title area moved | Our templates own the layout; both breadcrumb forms are styled |
| Pagination and calendars use new markup (`dialog`, `button`) | The CSS targets both forms |

## R4. Styling widgets of admin classes that do not use the theme

**Decision**: add Basecoat classes to the widgets of a form while its template renders, not through
`formfield_overrides`.

**Rationale**: with widgets replaced in an own `ModelAdmin`, every other admin class would look broken until it
is rewritten. Fields are deep-copied per form, so adding a class at render time is safe, and works for any admin class.
Composite widgets (related wrapper, split date-time) are walked, because passing a class from outside would remove
`vDateField`, which the calendar script needs.

## R5. Column display

**Decision**: the `display` decorator returns finished, escaped HTML instead of setting attributes a custom list renderer
reads.

**Rationale**: Django's own `result_list` and read-only fields then work unchanged on every version.

## R6. Delivering CSS

**Decision**: compile Tailwind 4.3 + Basecoat + our bridge into one minified file per Basecoat style pack, and ship them.
A theme from settings is served as a small versioned stylesheet by the admin site.

**Rationale**: no Node.js for users; no inline `<style>`, so a strict policy works.

**Alternatives considered**: inline style with a nonce (rejected: breaks page caching and needs `style-src` nonces on
Django 5.2, which has no built-in support).

## R7. JavaScript

**Decision**: Basecoat's scripts plus one own file; no Alpine.js, no HTMX.

**Rationale**: Alpine's standard build evaluates strings, which needs `unsafe-eval`. Conditional fields have
expressions in the same style, read by a small parser that never evaluates code.

## R8. Icons

**Decision**: Lucide, inlined as SVG from a packaged data file, with aliases for common Material Symbols names.

**Rationale**: Basecoat is designed around Lucide and styles direct `svg` children. An icon font needs a separate
download and flashes text. The aliases let projects keep the icon names they already use.
