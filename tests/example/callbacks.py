"""Callbacks for the settings."""


def environment(request):
    return "Development", "warning"


def book_count(request):
    from .library.models import Book

    return Book.objects.count()
