"""Callbacks for the settings."""

from basecoat_admin.dataclasses import SearchResult


def search(request, term):
    """An own result for the command search."""
    if term.lower() in "website of the shop":
        return [SearchResult("Website", "Opens the shop", "/", "globe")]
    return []


def environment(request):
    return "Development", "warning"


def theme(request):
    return "dark"


def book_count(request):
    from .library.models import Book

    return Book.objects.count()
