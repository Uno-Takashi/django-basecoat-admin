import pytest
from django.contrib.auth import get_user_model
from example.shop import data
from playwright.sync_api import expect

BARS = "canvas => canvas.chart.getDatasetMeta(0).data.map(bar => [bar.x, bar.y, bar.width])"


@pytest.fixture
def page(goto, configure):
    configure(DASHBOARD_CALLBACK="example.dashboard.dashboard")
    data.fill()
    return goto()


def test_charts(page):
    bar = page.get_by_role("img", name="Revenue by week")
    line = page.get_by_role("img", name="Orders by week")
    expect(bar).to_have_attribute("data-chart-initialized", "true")
    expect(line).to_have_attribute("data-chart-initialized", "true")
    assert all(width <= 24 for *_, width in bar.evaluate(BARS))
    # Only a chart with several series explains its colours.
    expect(page.locator(".component-chart .chart-legend")).to_have_count(1)
    line.hover()
    expect(page.locator(".chart-tooltip:visible .chart-tooltip-label")).to_have_text(
        ["All orders", "Express"]
    )


def test_charts_follow_the_colour_scheme(page):
    bar = page.get_by_role("img", name="Revenue by week")
    expect(bar).to_have_attribute("data-chart-initialized", "true")
    color = "canvas => canvas.chart.data.datasets[0].backgroundColor"
    light = bar.evaluate(color)
    page.get_by_role("button", name="Colour scheme").click()
    page.get_by_role("menuitemradio", name="Dark").click()
    page.wait_for_function(
        "([canvas, light]) => canvas.chart.data.datasets[0].backgroundColor !== light",
        arg=[bar.element_handle(), light],
    )


def test_the_numbers_as_a_table(page):
    page.get_by_text("Show as a table").first.click()
    expect(page.get_by_role("table").first.get_by_role("columnheader", name="Revenue")).to_be_visible()


def test_chart_of_points_without_labels(page, configure, goto):
    points = {"datasets": [{"label": "Sold", "data": [{"x": "May", "y": 3}, {"x": "June", "y": 5}]}]}
    broken = {"labels": ["a", "b"], "datasets": [{"label": "x", "data": [float("nan"), 1]}]}
    configure(DASHBOARD_CALLBACK=lambda _, context: {**context, "revenue": broken, "orders": points})
    page = goto()
    for name in ("Revenue by week", "Orders by week"):
        expect(page.get_by_role("img", name=name)).to_have_attribute("data-chart-initialized", "true")
    line = page.get_by_role("img", name="Orders by week")
    heights = line.evaluate("canvas => canvas.chart.getDatasetMeta(0).data.map(point => point.y)")
    assert len(heights) == 2
    assert heights[0] > heights[1]


def test_pages_without_a_chart_load_no_chart_scripts(goto):
    page = goto("shop/order/report/")
    expect(page.get_by_role("progressbar", name="Orders")).to_be_visible()
    assert page.evaluate("typeof Chart") == "undefined"
    assert get_user_model().objects.exists()
