# Development

## Set up

Everything runs in the Dev Container. It has uv, every supported Python, Node.js, gettext and a browser.

```bash
devcontainer up --workspace-folder .
devcontainer exec --workspace-folder . bash
```

In VS Code: "Reopen in Container". The commands below are run inside.

## The example project

```bash
uv run python tests/example/manage.py demo        # a database with a library and a shop
uv run python tests/example/manage.py runserver
```

Open http://localhost:8000/admin/ and sign in as `admin` with the password `admin`. The library uses plain Django admin
classes, the shop uses the options of this package.

VS Code forwards the port of the container. Without VS Code, run the two commands outside the container; they need only
uv.

## A preview without a server

```bash
uv run python scripts/build_preview.py build/preview
```

Open `build/preview/index.html` in a browser. It has the lists, forms and dialogs of the example project as static pages, in
twelve languages, and a menu to compare the styles. The first three objects of each list have pages (`--objects`). Saving, running
actions, autocomplete and searching in a list need a server. CI keeps the same folder as the artifact `preview`, and
publishes it to <https://uno-takashi.github.io/django-basecoat-admin/> once all tests on `main` have passed.

## Tests

| Command | |
|---|---|
| `uv run pytest` | Everything on the installed Django, in parallel with pytest-xdist |
| `uv run pytest -n0 -k name` | One test, without parallel processes, for debugging |
| `uv run pytest -m "not e2e"` | Without the browser |
| `uv run nox` | All twelve combinations of Django and Python, PyPy and the lowest versions, against the built package |
| `uv run nox -t django-6.1` | One Django with all its Python versions |
| `uv run nox -s lowest` | The lowest versions that `pyproject.toml` allows |
| `uv run nox -s coverage` | One coverage report from all versions that `nox` has run, in `build/coverage` |
| `E2E_BROWSER=firefox uv run pytest tests/e2e` | The browser tests in another browser: `firefox` or `webkit`, the engine of Safari |
| `uv run nox -s e2e` | The browser tests on Django 5.2 and 6.1, and on 6.1 in Chromium, Firefox and WebKit |
| `uv run nox -s package` | The wheel in a new, empty project, with `collectstatic` and hashed file names |
| `uv run ruff check . && uv run ruff format --check .` | Style |

CI fails when the tests reach less than 95 % of the lines and branches. The browser tests do not count. The
[report of `main`](https://uno-takashi.github.io/django-basecoat-admin/coverage/) is published with the preview.

CI also looks for keys and tokens in the whole history with [gitleaks](https://github.com/gitleaks/gitleaks). To check
before a push, run it outside the container:

```bash
docker run --rm -v "$PWD:/repo:ro" ghcr.io/gitleaks/gitleaks:v8.30.1 git /repo --redact --verbose
```

The browser tests include an accessibility check with axe. Every test fails when a page reports an error in the console.

## Stylesheets, scripts and icons

They are built from `frontend/` and committed, so that users need no Node.js.

```bash
npm --prefix frontend run build
npm --prefix frontend run check   # fails when the committed files are out of date
```

Build after every change in `frontend/src`, and after using a new Tailwind class in a template. The build also writes the
colour scales, the icons and `THIRD_PARTY_NOTICES.md`.

## Translations

`src/basecoat_admin/locale/` contains only the texts that Django does not translate itself. So do not use `makemessages`,
which would add all the others. Add new texts to `django.po` by hand and compile it:

```bash
cd src/basecoat_admin/locale/ja/LC_MESSAGES
msgfmt --check -o django.mo django.po
```

A new language is a new folder with these two files.

A test names every text without a translation, for each language, and fails when a compiled file is out of date.

## Architecture

```text
src/basecoat_admin/
  domain/        rules in plain Python: navigation, colours, conditions, grouping of actions
  application/   use cases and the interfaces they need: the frame of a page, the search
  adapters/      these interfaces on top of Django
  admin/         ModelAdmin and inlines
  contrib/       filters, form widgets, inlines without a foreign key
  sites.py  views.py  templatetags/  templates/
  compat.py      every difference between Django versions
```

`domain` and `application` do not import Django; a test makes sure of that. The rest is ordinary Django code, without an
abstraction over models, forms or templates. The reasons are in
[research.md](../specs/001-basecoat-admin-theme/research.md), the rules for changes in the
[constitution](../.specify/memory/constitution.md).

## Changes

Specifications are kept with [Spec Kit](https://github.com/github/spec-kit) in `specs/`. Every change is a small pull request.
If it changes the look, screenshots belong to it as an artifact:

```bash
uv run python scripts/screenshot.py artifacts books=/admin/library/book/ --dark
gh pr-artifact publish PR artifacts/Screenshots.md --attach artifacts/books-dark.png
```

A new option needs a test and a line in these documents.

## Repeated work

Two skills for Claude Code hold the steps: [`/maintenance`](../.claude/skills/maintenance/SKILL.md) updates the dependencies,
the actions and the assets, and [`/release`](../.claude/skills/release/SKILL.md) publishes a version. They ask before
anything becomes public.

## A release

`.github/workflows/release.yml` publishes to PyPI. It uses
[trusted publishing](https://docs.pypi.org/trusted-publishers/), so there is no token to keep. PyPI has to know the workflow
once: under *Publishing* in the account, add a pending publisher with the project `django-basecoat-admin`, the repository
`Uno-Takashi/django-basecoat-admin`, the workflow `release.yml` and the environment `pypi`. For trials, do the same on
[TestPyPI](https://test.pypi.org/manage/account/publishing/) with the environment `testpypi`.

1. In a pull request, set the version in `src/basecoat_admin/__init__.py`, date its entry in `CHANGELOG.md` as
   `## 0.1.0 (2026-01-31)`, and correct what `README.md` says about the status and the installation.
2. To rehearse, start the workflow by hand: `gh workflow run release.yml` builds and checks the files, and with
   `-f testpypi=true` it also publishes them to TestPyPI.
3. When CI on `main` has passed, publish a release: `gh release create v0.1.0 --target main --title 0.1.0`.

The workflow stops before publishing when the tag, the version and the changelog differ, or when CI has not passed on `main`
for this commit. After the upload it adds the wheel and the source package to the release on GitHub. A version on PyPI cannot
be replaced, only followed by the next one.
