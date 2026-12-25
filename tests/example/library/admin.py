"""Plain Django admin classes with as many of Django's own options as possible."""

from django.contrib import admin, messages

from .models import Author, Book, Copy, Genre, Loan, Review


@admin.action(description="Mark as out of print")
def out_of_print(modeladmin, request, queryset):
    updated = queryset.update(in_print=False)
    modeladmin.message_user(request, f"{updated} books are out of print.", messages.SUCCESS)


class CopyInline(admin.TabularInline):
    model = Copy
    extra = 1
    show_change_link = True


class ReviewInline(admin.StackedInline):
    model = Review
    extra = 0
    classes = ["collapse"]
    fields = [("reviewer", "rating"), "text"]


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ["name", "born", "website"]
    search_fields = ["name"]


@admin.register(Genre)
class GenreAdmin(admin.ModelAdmin):
    search_fields = ["name"]


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    actions = [out_of_print]
    actions_on_bottom = True
    autocomplete_fields = ["author"]
    date_hierarchy = "published"
    fieldsets = [
        (None, {"fields": ["title", "slug", ("author", "translator"), "format", "genres"]}),
        (
            "Sale",
            {"fields": [("price", "in_print"), "published"], "description": "What <b>customers</b> see."},
        ),
        ("More", {"fields": ["cover", "summary", "created"], "classes": ["collapse"]}),
    ]
    filter_horizontal = ["genres"]
    inlines = [CopyInline, ReviewInline]
    list_display = ["title", "author", "format", "price", "published", "in_print"]
    list_editable = ["price"]
    list_filter = ["format", "in_print", "published", "author"]
    list_per_page = 25
    list_select_related = ["author"]
    prepopulated_fields = {"slug": ["title"]}
    radio_fields = {"format": admin.HORIZONTAL}
    readonly_fields = ["created"]
    save_as = True
    save_on_top = True
    search_fields = ["title", "author__name"]
    search_help_text = "Title or author"


@admin.register(Copy)
class CopyAdmin(admin.ModelAdmin):
    list_display = ["book", "shelf", "acquired", "lent"]
    search_fields = ["shelf"]


@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = ["reader", "copy", "due", "returned"]
    raw_id_fields = ["copy"]
