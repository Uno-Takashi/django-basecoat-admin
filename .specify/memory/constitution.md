# django-basecoat-admin Constitution

## Core Principles

### I. The Django Admin Stays the Django Admin

The library restyles and extends `django.contrib.admin`; it does not replace it. Django's block names, element ids,
class hooks used by the admin's own JavaScript, URLs, permissions and form handling stay intact. A plain
`admin.ModelAdmin` that knows nothing about this library MUST render correctly in the theme.

### II. Dependencies Point Inward

The code is layered: `domain` (rules, plain Python) <- `application` (use cases and ports) <- the Django edge
(`adapters`, admin classes, template tags, templates). `domain` and `application` MUST NOT import Django, and `domain`
MUST NOT import `application`. An automated test enforces this. The Django edge is written as ordinary Django code:
no abstraction is added over `ModelAdmin`, the ORM or templates.

### III. Compatibility Is Proven, Not Claimed

A Django or Python version is supported only while the test matrix runs against it. Django 6.1 is always in the
matrix. Version differences are handled in one module (`compat.py`) and by feature detection; version comparisons
elsewhere are not allowed.

### IV. Familiar to django-unfold Users

Names, settings keys and behaviour follow django-unfold unless there is a stated reason. Every deliberate difference
and every missing feature is listed in `docs/unfold-parity.md`. Nothing is reported as supported without a test.

### V. Basecoat First

Visual components use Basecoat's documented markup and tokens. Custom CSS is only written for markup that Django
generates and we cannot change. Colours always come from Basecoat tokens, so themes and dark mode keep working.

### VI. Secure by Default

Templates contain no inline scripts, inline event handlers or inline style blocks, so a strict Content Security Policy
works. User content is always escaped. Search, actions and navigation never reveal what a user may not view.

## Technology Constraints

- Runtime dependency: Django only. Node.js is a development tool; compiled assets ship inside the wheel.
- Third-party assets are vendored at pinned versions, with their licences in `THIRD_PARTY_NOTICES.md`.
- django-unfold is a behavioural reference. Its code and templates are not copied.

## Development Workflow

- Work happens in the Dev Container. Specifications live in `specs/` (Spec Kit).
- Gates before a change is done: `ruff check`, `ruff format --check`, the parallel test suite (`pytest -n auto`), and
  the version matrix (`nox`).
- Behaviour is tested through real admin requests; domain rules have fast unit tests without a database.

## Governance

This constitution takes precedence over other conventions in the repository. Amendments are made in this file with a
version bump (major: a principle is removed or redefined; minor: one is added; patch: wording).

**Version**: 1.0.0 | **Ratified**: 2026-12-25 | **Last Amended**: 2026-12-25
