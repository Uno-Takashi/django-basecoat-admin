from importlib.util import find_spec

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
