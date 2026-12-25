import os
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path

import pytest

# The browser tests have their own dependency group.
collect_ignore = [] if find_spec("playwright") else ["e2e"]


@pytest.fixture
def superuser(db, django_user_model):
    return django_user_model.objects.create_superuser("boss", "boss@example.com", "secret")


@pytest.fixture
def admin(client, superuser):
    """A client that is signed in as a superuser."""
    client.force_login(superuser)
    return client


@pytest.fixture
def configure(settings):
    """`configure(KEY=value)` changes BASECOAT_ADMIN for one test."""

    def change(**values):
        settings.BASECOAT_ADMIN = {**getattr(settings, "BASECOAT_ADMIN", {}), **values}

    return change


@pytest.fixture(scope="session")
def preview(tmp_path_factory) -> Path:
    """The example project as static pages."""
    if not hasattr(os, "fork"):
        pytest.skip("The script needs a system with fork, such as the Dev Container")
    folder = tmp_path_factory.mktemp("preview")
    script = Path(__file__).parents[1] / "scripts/build_preview.py"
    subprocess.run(
        [sys.executable, script, folder, "--objects", "1", "--languages", "en", "ja", "ar"], check=True
    )
    return folder
