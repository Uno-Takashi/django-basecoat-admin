import time

import pytest
from django.contrib.auth import get_user_model
from example.dashboard import dashboard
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


def test_a_value_without_neighbours_is_a_point(page, configure, goto):
    line = {"labels": list("abcd"), "datasets": [{"label": "x", "data": [1, None, 2, 3]}]}
    configure(DASHBOARD_CALLBACK=lambda *args: {**dashboard(*args), "orders": line})
    line = goto().get_by_role("img", name="Orders by week")
    expect(line).to_have_attribute("data-chart-initialized", "true")
    radius = "canvas => canvas.chart.getDatasetMeta(0).data.map(point => point.options.radius)"
    assert line.evaluate(radius)[0] > 0
    assert line.evaluate(radius)[2:] == [0, 0]


def test_a_stylesheet_that_arrives_late(watched, configure, goto):
    """Safari does not wait for it before it runs the script."""

    def answer(route):
        time.sleep(0.4)
        route.continue_()

    navigation = [{"items": [{"title": f"Page {number}", "link": f"/{number}/"} for number in range(60)]}]
    navigation[0]["items"].append({"title": "Start", "link": "/admin/"})
    configure(DASHBOARD_CALLBACK="example.dashboard.dashboard", SIDEBAR={"navigation": navigation})
    data.fill()
    watched.route("**/css/vega*.css", answer)
    page = goto()
    line = page.get_by_role("img", name="Orders by week")
    expect(line).to_have_attribute("data-chart-initialized", "true")
    look = """canvas => {
        const { ctx, width, data } = canvas.chart;
        const [family] = getComputedStyle(document.body).fontFamily.split(",");
        return [ctx.font.includes(family), width === canvas.clientWidth, data.datasets[0].borderColor];
    }"""
    has_font, is_as_wide, color = line.evaluate(look)
    assert has_font
    assert is_as_wide
    assert color != "rgb(0, 0, 0)"
    expect(page.locator("#nav-sidebar").get_by_role("link", name="Start")).to_be_in_viewport()


def test_a_stylesheet_that_never_arrives(watched, configure, goto):
    configure(DASHBOARD_CALLBACK="example.dashboard.dashboard")
    data.fill()
    watched.route(
        "**/admin/",
        lambda route: route.fulfill(
            response=(answer := route.fetch()),
            body=answer.text().replace("</head>", '<link rel="stylesheet" href="/x.css" disabled></head>'),
        ),
    )
    page = goto()
    expect(page.locator("html[data-ready]")).to_have_count(1)
    expect(page.get_by_role("img", name="Orders by week")).to_have_attribute("data-chart-initialized", "true")


RADIUS = "canvas => canvas.chart.getDatasetMeta(0).data.map(point => point.options.radius)"


@pytest.mark.parametrize(
    "dataset",
    [
        {"data": {"a": 1, "b": 2}},
        {"data": [{"x": "a", "sold": 1}, {"x": "b", "sold": 2}], "parsing": {"yAxisKey": "sold"}},
    ],
)
def test_a_line_without_gaps_has_no_points(page, configure, goto, dataset):
    configure(DASHBOARD_CALLBACK=lambda *args: {**dashboard(*args), "orders": {"datasets": [dataset]}})
    line = goto().get_by_role("img", name="Orders by week")
    expect(line).to_have_attribute("data-chart-initialized", "true")
    assert line.evaluate(RADIUS) == [0, 0]


SHOWN = """canvas => canvas.chart.tooltip.opacity
    ? canvas.chart.tooltip.dataPoints.map((point) => [point.dataset.label, point.label, point.formattedValue])
    : []"""


def hover(page, chart, dataset: int, index: int) -> list:
    """Points at a value of the chart and returns what the tooltip shows."""
    page.mouse.move(0, 0)
    chart.scroll_into_view_if_needed()
    place = """([canvas, set, index]) => {
        const { x, y } = canvas.chart.getDatasetMeta(set).data[index];
        const { right } = canvas.chart.chartArea;
        return canvas.chart.options.indexAxis === 'y' ? [right - 5, y] : [Math.min(x, right - 1), y];
    }"""
    x, y = page.evaluate(place, [chart.element_handle(), dataset, index])
    chart.hover(position={"x": x, "y": y})
    page.wait_for_function("canvas => canvas.chart.tooltip.opacity", arg=chart.element_handle())
    return chart.evaluate(SHOWN)


def test_the_tooltip_of_bars_that_lie(page, configure, goto):
    data = {
        "labels": ["Tolkien", "Le Guin", "Pratchett"],
        "datasets": [{"label": "Sold", "data": [30, 12000, 45]}],
    }
    configure(DASHBOARD_CALLBACK=lambda *args: {**dashboard(*args), "revenue": data})
    page = goto()
    # The first chart of the example has no options.
    page.route(
        "**/admin/",
        lambda route: route.fulfill(
            response=(answer := route.fetch()),
            body=answer.text().replace(
                'data-options="{}"', 'data-options="{&quot;indexAxis&quot;: &quot;y&quot;}"'
            ),
        ),
    )
    page.reload()
    bars = page.get_by_role("img", name="Revenue by week")
    expect(bars).to_have_attribute("data-chart-initialized", "true")
    assert hover(page, bars, 0, 2) == [["Sold", "Pratchett", "45"]]


def test_the_tooltip_of_series_with_different_places(page, configure, goto):
    first = [{"x": "Jan", "y": 1}, {"x": "Feb", "y": 2}, {"x": "Apr", "y": 4}]
    second = [{"x": "Feb", "y": 5}, {"x": "Apr", "y": 6}]
    data = {"datasets": [{"label": "A", "data": first}, {"label": "B", "data": second}]}
    configure(DASHBOARD_CALLBACK=lambda *args: {**dashboard(*args), "orders": data})
    page = goto()
    line = page.get_by_role("img", name="Orders by week")
    expect(line).to_have_attribute("data-chart-initialized", "true")
    assert hover(page, line, 0, 1) == [["A", "Feb", "2"], ["B", "Feb", "5"]]
    assert hover(page, line, 0, 2) == [["A", "Apr", "4"], ["B", "Apr", "6"]]


def test_the_tooltip_of_a_missing_value(page, configure, goto):
    sold = {"label": "Sold", "data": [3, 4]}
    back = {"label": "Back", "data": [None, 1]}
    data = {"labels": ["May", "June"], "datasets": [sold, back]}
    configure(DASHBOARD_CALLBACK=lambda *args: {**dashboard(*args), "revenue": data})
    page = goto()
    bars = page.get_by_role("img", name="Revenue by week")
    expect(bars).to_have_attribute("data-chart-initialized", "true")
    assert hover(page, bars, 0, 0) == [["Sold", "May", "3"]]
    # The missing bar is nearer.
    assert hover(page, bars, 1, 0) == [["Sold", "May", "3"]]


def test_a_line_marks_the_place_of_the_tooltip(page):
    line = page.get_by_role("img", name="Orders by week")
    expect(line).to_have_attribute("data-chart-initialized", "true")
    drawn = """({ chart }) => {
      const { top, bottom } = chart.chartArea;
      const ratio = chart.currentDevicePixelRatio;
      const { x } = chart.getDatasetMeta(0).data[1];
      const pixels = chart.ctx.getImageData((x - 1) * ratio, top * ratio, 3 * ratio, (bottom - top) * ratio);
      return pixels.data.filter((value, index) => index % 4 === 3 && value > 0).length;
    }"""
    before = line.evaluate(drawn)
    hover(page, line, 0, 1)
    assert line.evaluate(drawn) > before + 100


def test_the_script_of_the_charts_does_not_arrive(page, goto):
    page.route("**/chart*.js", lambda route: route.abort())
    page = goto()
    expect(page.locator("html[data-ready]")).to_have_count(1)
    page.wait_for_load_state("networkidle")
    # The browser reports the file, the script does not add an error of its own.
    assert not [problem for problem in page.problems if "Event" in problem]
    page.problems.clear()


def test_a_chart_that_fails_leaves_the_others(page, configure, goto):
    options = {"scales": {"x": {"type": "time"}}}
    configure(DASHBOARD_CALLBACK=lambda *args: {**dashboard(*args), "from_zero": options})
    # The example draws the line last. Here it comes first.
    page.add_init_script("""
        const find = Document.prototype.querySelectorAll;
        Document.prototype.querySelectorAll = function (selector) {
            const found = [...find.call(this, selector)];
            return selector === 'canvas[data-chart]' ? found.reverse() : found;
        };
    """)
    page = goto()
    expect(page.get_by_role("img", name="Revenue by week")).to_have_attribute(
        "data-chart-initialized", "true"
    )
    assert len(page.problems) == 1
    page.problems.clear()


@pytest.mark.parametrize("options", [{}, {"scales": {"y1": {"position": "right"}}}])
def test_the_axes_of_a_chart_have_their_units(page, configure, goto, options):
    data = {
        "labels": ["May", "June"],
        "datasets": [
            {"label": "Margin", "data": [5, 6], "yAxisID": "y1", "suffixYAxis": "%"},
            {"label": "Revenue", "data": [30, 40], "suffixYAxis": "EUR"},
        ],
    }
    configure(DASHBOARD_CALLBACK=lambda *args: {**dashboard(*args), "orders": data, "from_zero": options})
    line = goto().get_by_role("img", name="Orders by week")
    expect(line).to_have_attribute("data-chart-initialized", "true")
    labels = "(canvas, axis) => canvas.chart.scales[axis].ticks.map((tick) => tick.label)"
    assert all(label.endswith("EUR") for label in line.evaluate(labels, "y"))
    assert all(label.endswith("%") for label in line.evaluate(labels, "y1"))
    axes = "canvas => [0, 1].map((number) => canvas.chart.getDatasetMeta(number).yAxisID)"
    assert line.evaluate(axes) == ["y1", "y"]


def test_only_the_axes_of_the_series(page, configure, goto):
    datasets = [{"label": name, "data": [5, 6], "yAxisID": name} for name in ("left", "right")]
    data = {"labels": ["May", "June"], "datasets": datasets}
    options = {"scales": {"left": {"axis": "y"}, "right": {"axis": "y", "position": "right"}}}
    configure(DASHBOARD_CALLBACK=lambda *args: {**dashboard(*args), "orders": data, "from_zero": options})
    line = goto().get_by_role("img", name="Orders by week")
    expect(line).to_have_attribute("data-chart-initialized", "true")
    scales = """canvas => Object.values(canvas.chart.scales)
        .filter(({ options }) => options.display).map(({ id }) => id)"""
    assert set(line.evaluate(scales)) == {"x", "left", "right"}
    data["datasets"] = []
    page.reload()
    expect(line).to_have_attribute("data-chart-initialized", "true")
    assert set(line.evaluate(scales)) == {"x", "y", "left", "right"}


def test_an_axis_of_names(page, configure, goto):
    data = {"labels": ["Mon", "Tue"], "datasets": [{"label": "Lamp", "data": ["ON", "OFF"]}]}
    options = {"scales": {"y": {"type": "category", "labels": ["ON", "OFF"]}}}
    configure(DASHBOARD_CALLBACK=lambda *args: {**dashboard(*args), "orders": data, "from_zero": options})
    line = goto().get_by_role("img", name="Orders by week")
    expect(line).to_have_attribute("data-chart-initialized", "true")
    assert line.evaluate("canvas => canvas.chart.scales.y.ticks.map((tick) => tick.label)") == ["ON", "OFF"]


def test_own_options_for_the_points(page, configure, goto):
    options = {"elements": {"point": {"radius": 5}}}
    configure(DASHBOARD_CALLBACK=lambda *args: {**dashboard(*args), "from_zero": options})
    line = goto().get_by_role("img", name="Orders by week")
    expect(line).to_have_attribute("data-chart-initialized", "true")
    assert set(line.evaluate(RADIUS)) == {5}
    assert line.evaluate("canvas => canvas.chart.getDatasetMeta(0).dataset.options.borderWidth") == 2


def test_bars_that_lie_have_their_labels(page, configure, goto):
    data = {
        "labels": ["Emma", "Persuasion"],
        "datasets": [{"label": "Sold", "data": [3, 4], "suffixYAxis": "kg"}],
    }
    options = {"indexAxis": "y"}
    configure(DASHBOARD_CALLBACK=lambda *args: {**dashboard(*args), "orders": data, "from_zero": options})
    page = goto()
    # The example has this chart as a line. The script reads the kind of the chart from the page.
    page.route(
        "**/admin/",
        lambda route: route.fulfill(
            response=(answer := route.fetch()),
            body=answer.text().replace('data-type="line"', 'data-type="bar"'),
        ),
    )
    page.reload()
    bars = page.get_by_role("img", name="Orders by week")
    expect(bars).to_have_attribute("data-chart-initialized", "true")
    labels = "(canvas, axis) => canvas.chart.scales[axis].ticks.map((tick) => tick.label)"
    assert bars.evaluate(labels, "y") == ["Emma", "Persuasion"]
    assert bars.evaluate(labels, "x")[0] == "0 kg"


def test_own_options_keep_the_colours_of_the_theme(page, configure, goto):
    options = {
        "plugins": {"legend": {"position": "top"}, "title": {"display": True, "text": "x"}, "tooltip": False},
        "scales": {"y": {"grid": {"lineWidth": 2}}},
    }
    configure(DASHBOARD_CALLBACK=lambda *args: {**dashboard(*args), "from_zero": options})
    page = goto()
    line = page.get_by_role("img", name="Orders by week")
    expect(line).to_have_attribute("data-chart-initialized", "true")
    quiet, grid = (
        page.evaluate(
            """name => {
              const probe = document.body.appendChild(document.createElement('i'));
              probe.style.setProperty('--grid', 'color-mix(in oklab, var(--border) 50%, transparent)');
              probe.style.color = `var(${name})`;
              return getComputedStyle(probe).color;
            }""",
            name,
        )
        for name in ("--muted-foreground", "--grid")
    )
    found = line.evaluate(
        """({ chart: { options: { plugins, scales } } }) => [
          plugins.legend.position, plugins.legend.labels.color,
          plugins.title.color, scales.y.grid.color, scales.x.ticks.color,
        ]"""
    )
    assert found == ["top", quiet, quiet, grid, quiet]


def test_pages_without_a_chart_load_no_chart_scripts(goto):
    page = goto("shop/order/report/")
    expect(page.get_by_role("progressbar", name="Orders")).to_be_visible()
    assert page.evaluate("typeof Chart") == "undefined"
    assert get_user_model().objects.exists()


def test_a_container_is_centred(page):
    page.set_viewport_size({"width": 1920, "height": 900})
    left, width, right = page.locator(".dashboard-section").evaluate(
        """section => {
          const box = section.appendChild(document.createElement('div'));
          box.className = 'container';
          const [outer, inner] = [section, box].map(element => element.getBoundingClientRect());
          return [inner.left - outer.left, inner.width, outer.right - inner.right];
        }"""
    )
    assert (left, width, right) == (120, 1200, 120)
