"""Django's own scripts, which know the forms only by their ids and classes."""

import datetime
import re

import pytest
from django import VERSION
from django.contrib import admin as django_admin
from example.library.models import Author, Book, Loan
from playwright.sync_api import expect


@pytest.fixture
def form(goto, library):
    return goto(f"library/book/{library.pk}/change/")


def test_tabular_inline(form, library):
    group = form.locator("#copies-group")
    rows = group.locator("tr.form-row:not(.empty-form)")
    before = rows.count()
    group.locator(".add-row a").click()
    expect(rows).to_have_count(before + 1)
    rows.last.locator("input[name$=shelf]").fill("AUS-9")
    rows.nth(before - 1).locator(".inline-deletelink").click()
    expect(rows).to_have_count(before)
    form.get_by_role("button", name="Save and continue editing").first.click()
    expect(form.get_by_text("was changed successfully")).to_be_visible()
    assert sorted(library.copies.values_list("shelf", flat=True)) == ["AUS-1", "AUS-9"]


def test_stacked_inline(form, library):
    group = form.locator("#reviews-group")
    group.locator("summary").first.click()
    group.locator(".add-row a").click()
    new = group.locator(".inline-related:not(.empty-form)").last
    expect(new.locator(".inline_label")).to_have_text("#2")
    new.locator("input[name$=reviewer]").fill("Ayla")
    new.locator("input[name$=rating]").fill("5")
    new.locator("textarea").fill("Read it twice.")
    form.get_by_role("button", name="Save and continue editing").first.click()
    expect(form.get_by_text("was changed successfully")).to_be_visible()
    assert library.reviews.count() == 2


def test_dual_list(form, library):
    form.locator("#id_genres_from").select_option(label="Romance")
    form.locator("#id_genres_add, #id_genres_add_link").first.click()
    expect(form.locator("#id_genres_to option")).to_have_text(["Romance"])
    form.locator("#id_genres_input").press_sequentially("hor")
    expect(form.locator("#id_genres_from option")).to_have_text(["Horror"])
    form.get_by_role("button", name="Save and continue editing").first.click()
    expect(form.get_by_text("was changed successfully")).to_be_visible()
    assert [genre.name for genre in library.genres.all()] == ["Romance"]


def test_autocomplete(form, library):
    form.locator(".field-author .select2-selection").click()
    form.locator(".select2-search__field").fill("wells")
    options = form.locator(".select2-results__option")
    expect(options).to_have_text(["H. G. Wells"])  # A click while the list changes chooses nothing.
    options.click()
    form.get_by_role("button", name="Save and continue editing").first.click()
    expect(form.get_by_text("was changed successfully")).to_be_visible()
    library.refresh_from_db()
    assert library.author.name == "H. G. Wells"


def test_related_object_in_a_popup(form):
    with form.expect_popup() as opened:
        form.locator("#add_id_translator").click()
    popup = opened.value
    popup.locator("#id_name").fill("Mori Ōgai")
    popup.get_by_role("button", name="Save").first.click()
    expect(form.locator("#id_translator option:checked")).to_have_text("Mori Ōgai")


def test_slug_follows_the_title(goto):
    page = goto("library/book/add/")
    page.locator("#id_title").press_sequentially("I Am a Cat")
    expect(page.locator("#id_slug")).to_have_value("i-am-a-cat")


def test_calendar_and_clock(goto):
    loan = Loan.objects.get()
    page = goto(f"library/loan/{loan.pk}/change/")
    due = page.locator(".field-due")
    due.locator(":is(a, button):has(.date-icon)").click()
    calendar = page.locator(".calendarbox:visible")
    calendar.locator(".calendarnav-next").click()
    calendar.get_by_text("15", exact=True).click()
    expect(page.locator("#id_due_0")).to_have_value("2026-06-15")
    due.locator(":is(a, button):has(.clock-icon)").click()
    page.locator(".clockbox:visible").get_by_text("Noon").click()
    expect(page.locator("#id_due_1")).to_have_value("12:00:00")
    page.get_by_role("button", name="Save", exact=True).first.click()
    expect(page.get_by_text("was changed successfully")).to_be_visible()
    loan.refresh_from_db()
    assert loan.due == datetime.datetime(2026, 6, 15, 12, tzinfo=datetime.timezone.utc)


def test_raw_id_lookup(goto):
    page = goto(f"library/loan/{Loan.objects.get().pk}/change/")
    with page.expect_popup() as opened:
        page.locator("#lookup_id_copy").click()
    popup = opened.value
    link = popup.get_by_role("link", name="Emma").first
    link.click(trial=True)
    # The link closes its own window, sometimes before an ordinary click returns, which then fails.
    with popup.expect_event("close"):
        link.evaluate("link => setTimeout(() => link.click())")
    expect(page.locator("#id_copy")).not_to_have_value("")


def test_enter_saves(form, library):
    title = form.locator("#id_title")
    title.fill("Emma II")
    title.press("Enter")
    expect(form.get_by_text("was changed successfully")).to_be_visible()
    assert Book.objects.get(pk=library.pk).title == "Emma II"


def test_users_without_a_password(goto):
    page = goto("auth/user/add/")
    password = page.locator(".field-password1")
    expect(password).to_be_visible()
    page.get_by_label("Disabled").check()
    expect(password).to_be_hidden()


@pytest.mark.skipif(VERSION < (6, 1), reason="Fields refer to the note from Django 6.1 on")
def test_the_note_about_the_time_zone_belongs_to_its_fields(goto):
    page = goto()
    page.add_init_script("Date.prototype.getTimezoneOffset = () => -540")
    goto("shop/order/add/")
    for index in (0, 1):
        expect(page.locator(f"#id_placed_{index}")).to_have_accessible_description(
            re.compile("Enter times in")
        )


def test_dual_lists_in_a_table_can_be_read(goto, library, monkeypatch):
    class BookInline(django_admin.TabularInline):
        model = Book
        fk_name = "author"
        fields = ["title", "slug", "genres", "published", "price", "summary"]
        filter_horizontal = ["genres"]
        extra = 0

    monkeypatch.setattr(django_admin.site._registry[Author], "inlines", [BookInline])
    page = goto(f"library/author/{library.author_id}/change/")
    for part in (".selector-available", ".selector-chosen"):
        assert page.locator(f"#books-0 {part}").bounding_box()["width"] >= 200
