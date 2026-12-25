# Implementation Plan: Basecoat theme for the Django admin

**Branch**: `001-basecoat-admin-theme` | **Date**: 2026-12-25 | **Spec**: [spec.md](./spec.md)

## Summary

A reusable Django app that overrides the admin templates with Basecoat markup, replaces the default admin site with one
that reads a settings dictionary, and offers `ModelAdmin`, inline, action, display, filter and widget classes.
Rules live in a Django-free core; the edge is ordinary Django code. See [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.10 to 3.15, PyPy 3.11; JavaScript (no build step for our own file)

**Primary Dependencies**: Django 5.2, 6.0, 6.1. Vendored: basecoat-css 1.5.2, Lucide 1.96, Chart.js 4.6. Development:
Tailwind CSS 4.3, uv, nox, ruff

**Storage**: none of its own (interface state in `localStorage`)

**Testing**: pytest, pytest-django, pytest-xdist (`-n auto` by default), Playwright for browser tests, nox for the matrix

**Target Platform**: any Django deployment; current evergreen browsers

**Project Type**: library

**Performance Goals**: no extra database queries on lists (SC-004)

**Constraints**: strict Content Security Policy; no Node.js for users

**Scale/Scope**: about 40 templates, 8 style packs, 8 user stories

## Constitution Check

| Principle | How it is met |
|---|---|
| I. The Django admin stays | Same blocks, ids and class hooks; plain admin classes are part of the test project |
| II. Dependencies inward | `tests/unit/test_architecture.py` reads the imports of each layer |
| III. Compatibility proven | `noxfile.py` runs the suite per version; `compat.py` holds the differences |
| IV. Familiar and documented | `tests/unit/test_docs.py` compares the documents with the code; `docs/limits.md` |
| V. Basecoat first | Components use Basecoat markup; bridge CSS only for Django's generated markup |
| VI. Secure by default | Browser tests run with a strict policy and fail on violations |

No violations.

## Project Structure

### Documentation (this feature)

```text
specs/001-basecoat-admin-theme/
├── spec.md, plan.md, research.md, data-model.md, quickstart.md, tasks.md
├── checklists/requirements.md
└── contracts/public-api.md
```

### Source Code (repository root)

```text
src/basecoat_admin/
├── domain/          # rules; plain Python: navigation, theme, actions, conditions, labels, progress, search, icons
├── application/     # use cases and ports: shell (page frame), search
├── adapters/        # Django implementations of the ports, and what the template tags need
├── admin/           # ModelAdmin, inlines (public)
├── contrib/         # filters, forms, inlines (public)
├── templatetags/    # basecoat_admin
├── templates/       # admin/, registration/, basecoat_admin/
├── static/          # compiled CSS, scripts
├── compat.py        # Django version differences
├── sites.py  decorators.py  widgets.py  sections.py  paginator.py  components.py  apps.py  checks.py
frontend/            # CSS source and the asset build (Node.js, development only)
tests/
├── unit/            # domain and application, without a database
├── integration/     # admin requests against the example project
├── e2e/             # browser tests with a strict policy
└── example/         # the example project, also used for the demo
```

**Structure Decision**: a single `src` layout package. The three inner directories follow Clean Architecture; public
modules sit at the package root, where Django users expect them.

## Complexity Tracking

Not needed.
