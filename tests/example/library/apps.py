from django.apps import AppConfig


class LibraryConfig(AppConfig):
    """Uses nothing but `django.contrib.admin`, to show that the theme needs no code changes."""

    name = "example.library"
    default_auto_field = "django.db.models.BigAutoField"
