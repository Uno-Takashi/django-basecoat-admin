"""The version matrix. `uv run nox` runs everything; `uv run nox -t django-6.1` runs one Django."""

import json
import os
import shutil
from pathlib import Path

import nox

nox.options.default_venv_backend = "uv"
nox.options.sessions = ["lint", "tests", "lowest"]

# Every combination that the Django release itself supports.
MATRIX = [
    ("5.2", "3.10"),
    ("5.2", "3.11"),
    ("5.2", "3.12"),
    ("5.2", "3.13"),
    ("5.2", "3.14"),
    ("6.0", "3.12"),
    ("6.0", "3.13"),
    ("6.0", "3.14"),
    ("6.1", "3.12"),
    ("6.1", "3.13"),
    ("6.1", "3.14"),
    ("6.1", "3.15"),
    ("5.2", "pypy3.11"),
]


@nox.session
@nox.parametrize(
    ("django", "python"),
    [
        # PyPy is slow, so it has a tag of its own.
        nox.param(d, p, id=f"django={d}, python={p}", tags=["pypy" if "pypy" in p else f"django-{d}"])
        for d, p in MATRIX
    ],
)
def tests(session: nox.Session, django: str) -> None:
    """Unit and integration tests, in parallel, against the built package."""
    project = nox.project.load_toml("pyproject.toml")
    session.install(f"django~={django}.0", *nox.project.dependency_groups(project, "test"))
    # Always build it again: uv does not notice changes in the sources.
    session.install("--reinstall-package", project["project"]["name"], ".")
    session.run("python", "-m", "django", "--version")
    # Django itself does not start on PyPy while coverage is measured.
    cov = [] if "pypy" in str(session.python) else ["--cov", "--cov-report="]
    session.run(
        *("pytest", "tests", "-m", "not e2e", *cov, *session.posargs),
        env={"COVERAGE_FILE": f".coverage.{django}-{session.python}"},
    )


@nox.session(python="3.10")
def lowest(session: nox.Session) -> None:
    """The oldest versions that `pyproject.toml` allows, not only the last patch release of each Django."""
    project = nox.project.load_toml("pyproject.toml")
    session.install("--resolution=lowest-direct", "--reinstall-package", project["project"]["name"], ".")
    session.install(*nox.project.dependency_groups(project, "test"))
    session.run("python", "-m", "django", "--version")
    # The first releases of Django 5.2 lack a few texts in some languages.
    skipped = "tests/integration/test_translations.py"
    session.run("pytest", "tests", "-m", "not e2e", "--ignore", skipped, *session.posargs)


@nox.session(python="3.14")
@nox.parametrize(
    ("django", "browser"),
    [("5.2", "chromium"), ("6.1", "chromium"), ("6.1", "firefox"), ("6.1", "webkit")],
)
def e2e(session: nox.Session, django: str, browser: str) -> None:
    """The scripts of Django and of the theme in the engines of Chrome, Firefox and Safari."""
    project = nox.project.load_toml("pyproject.toml")
    session.install(f"django~={django}.0", *nox.project.dependency_groups(project, "test", "e2e"))
    session.install("--reinstall-package", project["project"]["name"], ".")
    session.run("playwright", "install", *(["--with-deps"] if "CI" in os.environ else []), browser)
    session.run(
        *("pytest", "tests/e2e", "-n", "4", "--dist", "load", *session.posargs), env={"E2E_BROWSER": browser}
    )


@nox.session(python="3.14")
@nox.parametrize("django", ["5.2", "6.0", "6.1"])
def package(session: nox.Session, django: str) -> None:
    """The wheel with nothing but Django, in a new project with the settings of a production server.

    Argument: a wheel that is already built.
    """
    folder = Path(session.create_tmp())
    for old in ("dist", "project"):
        shutil.rmtree(folder / old, ignore_errors=True)
    if session.posargs:
        [wheel] = session.posargs
    else:
        session.run("uv", "build", "--quiet", "--out-dir", str(folder / "dist"), external=True)
        [wheel] = map(str, (folder / "dist").glob("*.whl"))
    session.install(f"django~={django}.0", wheel)
    project = folder / "project"
    project.mkdir()
    session.run("python", "scripts/check_package.py", str(project))


@nox.session(python="3.14")
def coverage(session: nox.Session) -> None:
    """One report from all the versions that `tests` has run on. Arguments: the folder for the pages."""
    folder = Path(*(session.posargs or ["build/coverage"]))
    session.install("coverage>=7.10")
    session.run("coverage", "combine", "--keep")
    session.run("coverage", "html", "--quiet", "--directory", str(folder))
    total = session.run("coverage", "report", "--format=total", silent=True).strip()
    badge = {"schemaVersion": 1, "label": "coverage", "message": f"{total}%", "color": "brightgreen"}
    (folder / "badge.json").write_text(json.dumps(badge), encoding="utf-8")
    session.run("coverage", "report", "--fail-under=95")


@nox.session
def lint(session: nox.Session) -> None:
    session.install("ruff")
    session.run("ruff", "check", ".")
    session.run("ruff", "format", "--check", ".")
