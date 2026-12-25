"""The version matrix. `uv run nox` runs everything; `uv run nox -t django-6.1` runs one Django."""

from pathlib import Path

import nox

nox.options.default_venv_backend = "uv"
nox.options.sessions = ["lint", "tests"]

# Every combination that the Django release itself supports, from Python 3.12.
MATRIX = [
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
]


@nox.session
@nox.parametrize(
    ("django", "python"),
    [nox.param(d, p, id=f"django={d}, python={p}", tags=[f"django-{d}"]) for d, p in MATRIX],
)
def tests(session: nox.Session, django: str) -> None:
    """Unit and integration tests, in parallel, against the built package."""
    project = nox.project.load_toml("pyproject.toml")
    session.install(f"django~={django}.0", *nox.project.dependency_groups(project, "test"))
    # Always build it again: uv does not notice changes in the sources.
    session.install("--reinstall-package", project["project"]["name"], ".")
    session.run("python", "-m", "django", "--version")
    session.run("pytest", "tests", "-m", "not e2e", *session.posargs)


@nox.session(python="3.14")
@nox.parametrize("django", ["5.2", "6.1"])
def e2e(session: nox.Session, django: str) -> None:
    """The scripts of Django and of the theme in a browser: the oldest and the newest markup."""
    project = nox.project.load_toml("pyproject.toml")
    session.install(f"django~={django}.0", *nox.project.dependency_groups(project, "test", "e2e"))
    session.install("--reinstall-package", project["project"]["name"], ".")
    session.run("playwright", "install", *(["--with-deps"] if "CI" in session.env else []), "chromium")
    session.run("pytest", "tests/e2e", "-n", "4", "--dist", "load", *session.posargs)


@nox.session(python="3.14")
@nox.parametrize("django", ["5.2", "6.0", "6.1"])
def package(session: nox.Session, django: str) -> None:
    """The wheel with nothing but Django, in a new project with the settings of a production server."""
    folder = Path(session.create_tmp())
    session.run("uv", "build", "--quiet", "--out-dir", str(folder / "dist"), external=True)
    [wheel] = (folder / "dist").glob("*.whl")
    session.install(f"django~={django}.0", str(wheel))
    project = folder / "project"
    project.mkdir()
    session.run("python", "scripts/check_package.py", str(project))


@nox.session
def lint(session: nox.Session) -> None:
    session.install("ruff")
    session.run("ruff", "check", ".")
    session.run("ruff", "format", "--check", ".")
