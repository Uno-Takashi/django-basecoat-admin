import pytest
from example.shop.models import Category, Product
from playwright.sync_api import expect


@pytest.fixture
def product(library):
    return Product.objects.create(name="Pot", sku="P1", price=28, tags=["gift"], weight=300)


@pytest.fixture
def form(goto, product):
    return goto(f"shop/product/{product.pk}/change/")


def test_list_of_values(form, product):
    tags = form.locator("[name=tags]")
    expect(tags).to_have_count(1)
    form.get_by_role("button", name="Add", exact=True).click()
    expect(tags).to_have_count(2)
    expect(tags.nth(1)).to_be_focused()
    expect(tags.nth(1)).to_have_value("")
    tags.nth(1).fill("new")
    form.get_by_role("button", name="Remove", exact=True).first.click()
    expect(tags).to_have_count(1)
    expect(tags).to_have_value("new")
    form.get_by_role("button", name="Save and continue editing").click()
    expect(form.get_by_text("was changed successfully")).to_be_visible()
    product.refresh_from_db()
    assert product.tags == ["new"]
    # The last field stays, but empty.
    form.get_by_role("button", name="Remove", exact=True).click()
    expect(tags).to_have_value("")


def test_an_empty_colour_stays_empty(goto, library):
    category = Category.objects.create(name="Tea", colour="")
    page = goto(f"shop/category/{category.pk}/change/")
    none = page.get_by_label("No colour")
    expect(none).to_be_checked()
    page.get_by_label("Name").fill("Coffee")
    page.get_by_role("button", name="Save and continue editing").click()
    expect(page.get_by_text("was changed successfully")).to_be_visible()
    category.refresh_from_db()
    assert (category.name, category.colour) == ("Coffee", "")
    page.wait_for_load_state()
    page.get_by_label("Colour", exact=True).fill("#ff0000")
    expect(none).not_to_be_checked()
    with page.expect_navigation():  # The message of the first time is still there.
        page.get_by_role("button", name="Save and continue editing").click()
    category.refresh_from_db()
    assert category.colour == "#ff0000"


def test_switch_and_cards(form, product):
    expect(form.locator("#id_weight")).to_be_visible()
    form.get_by_role("switch", name="Is digital").click()
    expect(form.locator("#id_weight")).to_be_hidden()
    expect(form.locator("#id_download")).to_be_visible()
    form.get_by_text("Only online").click()
    form.get_by_role("button", name="Save and continue editing").click()
    expect(form.get_by_text("was changed successfully")).to_be_visible()
    product.refresh_from_db()
    assert (product.is_digital, product.sold) == (True, "online")


@pytest.mark.parametrize("supported", [True, False])
def test_text_area_grows(goto, product, supported):
    page = goto()
    if not supported:
        page.add_init_script("CSS.supports = () => false")
        page.add_init_script(
            "addEventListener('DOMContentLoaded', () => {"
            "document.querySelector('#id_description').style.fieldSizing = 'fixed'})"
        )
    goto(f"shop/product/{product.pk}/change/")
    area = page.locator("#id_description")
    before = area.bounding_box()["height"]
    area.fill("line\n" * 12)
    assert area.bounding_box()["height"] > before + 100
