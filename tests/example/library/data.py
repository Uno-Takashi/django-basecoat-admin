"""Sample data. The same every time, so that screenshots can be compared."""

import datetime
from decimal import Decimal

from django.contrib.admin.models import ADDITION, CHANGE, DELETION, LogEntry
from django.contrib.contenttypes.models import ContentType
from django.utils.text import slugify
from django.utils.timezone import make_aware

from .models import Author, Book, Copy, Genre, Loan, Review

BOOKS = [
    ("Pride and Prejudice", "Jane Austen", 1813, ["Classic", "Romance"]),
    ("Emma", "Jane Austen", 1815, ["Classic", "Romance"]),
    ("Frankenstein", "Mary Shelley", 1818, ["Classic", "Horror", "Science fiction"]),
    ("Moby-Dick", "Herman Melville", 1851, ["Classic", "Adventure"]),
    ("Kokoro", "Natsume Sōseki", 1914, ["Classic"]),
    ("I Am a Cat", "Natsume Sōseki", 1905, ["Classic", "Satire"]),
    ("The Time Machine", "H. G. Wells", 1895, ["Science fiction"]),
    ("The War of the Worlds", "H. G. Wells", 1898, ["Science fiction"]),
    ("Dracula", "Bram Stoker", 1897, ["Horror"]),
    ("Middlemarch", "George Eliot", 1871, ["Classic"]),
    ("Jane Eyre", "Charlotte Brontë", 1847, ["Classic", "Romance"]),
    ("The Jungle Book", "Rudyard Kipling", 1894, ["Adventure"]),
]


def fill(user) -> None:
    if Book.objects.exists():
        return
    formats = list(Book.Format)
    books = []
    for number, (title, author_name, year, genres) in enumerate(BOOKS):
        author, _ = Author.objects.get_or_create(name=author_name)
        book = Book.objects.create(
            title=title,
            slug=slugify(title),
            author=author,
            format=formats[number % 3],
            published=datetime.date(year, 1 + number % 12, 1 + number),
            price=Decimal("7.90") + number,
            in_print=number % 4 != 3,
            summary=f"{title}, first published in {year}.",
        )
        book.genres.set(Genre.objects.get_or_create(name=name)[0] for name in genres)
        books.append(book)
        for shelf in range(1 + number % 3):
            copy = Copy.objects.create(book=book, shelf=f"{author_name.split()[-1][:3].upper()}-{shelf + 1}")
    Review.objects.create(book=books[0], reviewer="Ayla", rating=5, text="Read it twice.")
    Review.objects.create(book=books[0], reviewer="Noor", rating=4, text="Better than the film.")
    Loan.objects.create(copy=copy, reader="Sam", due=make_aware(datetime.datetime(2026, 5, 4, 18)))
    LogEntry.objects.log_actions(user.pk, [books[0]], ADDITION, change_message=[{"added": {}}])
    LogEntry.objects.log_actions(
        user.pk, [books[1]], CHANGE, change_message=[{"changed": {"fields": ["Price"]}}], single_object=True
    )
    LogEntry.objects.create(
        user=user,
        content_type=ContentType.objects.get_for_model(Book),
        object_id="999",
        object_repr="Untitled draft",
        action_flag=DELETION,
    )
