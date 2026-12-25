from django.db import models
from django.urls import reverse


class Author(models.Model):
    name = models.CharField(max_length=120)
    born = models.DateField(null=True, blank=True)
    website = models.URLField(blank=True)
    biography = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Genre(models.Model):
    name = models.CharField(max_length=60, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Book(models.Model):
    class Format(models.TextChoices):
        HARDCOVER = "hardcover", "Hardcover"
        PAPERBACK = "paperback", "Paperback"
        EBOOK = "ebook", "E-book"

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    author = models.ForeignKey(Author, on_delete=models.PROTECT, related_name="books")
    translator = models.ForeignKey(
        Author, on_delete=models.SET_NULL, null=True, blank=True, related_name="translations"
    )
    genres = models.ManyToManyField(Genre, blank=True, related_name="books")
    format = models.CharField(max_length=10, choices=Format, default=Format.PAPERBACK)
    published = models.DateField()
    price = models.DecimalField(max_digits=8, decimal_places=2)
    in_print = models.BooleanField(
        "in print", default=True, help_text="Can still be ordered from the publisher."
    )
    cover = models.FileField(upload_to="covers", blank=True)
    summary = models.TextField(blank=True, help_text="Shown on the <em>public</em> page.")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["title"]

    def __str__(self) -> str:
        return self.title

    def get_absolute_url(self) -> str:
        return f"/books/{self.slug}/"


class Copy(models.Model):
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="copies")
    shelf = models.CharField(max_length=20)
    acquired = models.DateField(null=True, blank=True)
    lent = models.BooleanField(default=False)

    class Meta:
        verbose_name_plural = "copies"

    def __str__(self) -> str:
        return f"{self.book} ({self.shelf})"


class Review(models.Model):
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="reviews")
    reviewer = models.CharField(max_length=80)
    rating = models.PositiveSmallIntegerField(default=3)
    text = models.TextField()

    def __str__(self) -> str:
        return f"{self.reviewer}: {self.rating}"


class Loan(models.Model):
    copy = models.ForeignKey(Copy, on_delete=models.CASCADE)
    reader = models.CharField(max_length=80)
    due = models.DateTimeField()
    returned = models.BooleanField(null=True, blank=True)

    def __str__(self) -> str:
        return f"{self.reader}, due {self.due:%Y-%m-%d}"

    def get_absolute_url(self) -> str:
        return reverse("admin:library_loan_change", args=[self.pk])
