"""Components for dashboards and other own pages, and the tags they need."""

import json
import re
from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth.models import Permission
from django.template import Context, Template, TemplateSyntaxError
from django.views import View

from basecoat_admin.components import BaseComponent, register_component
from basecoat_admin.views import ModelAdminViewMixin


def render(source: str, **context) -> str:
    html = Template("{% load basecoat_admin %}" + source).render(Context(context))
    return " ".join(html.split())


def component(template: str, arguments: str = "", children: str = "", /, **context) -> str:
    return render(
        f'{{% component "basecoat_admin/components/{template}.html" {arguments} %}}'
        f"{children}{{% endcomponent %}}",
        **context,
    )


# The tags


def test_children_see_the_page_but_the_component_does_not():
    html = component("card", "with title=name", "{{ name }}", name="A <b>", footer="hidden")
    assert "A &lt;b&gt;</h2>" in html
    assert "<section>A &lt;b&gt;</section>" in html
    assert "hidden" not in html
    assert "hidden" in component("card", "with title=name include_context", name="x", footer="hidden")
    # What is passed wins against the page.
    assert "<h2>passed</h2>" in component("card", "include_context with title='passed'", title="page")


def test_components_inside_of_others():
    html = render(
        '{% component "basecoat_admin/components/card.html" with title="Outer" %}'
        '{% component "basecoat_admin/components/card.html" %}{{ title|default:"none" }}{% endcomponent %}'
        "{% endcomponent %}"
    )
    assert html.count("<h2>") == 1
    assert "Outer</section>" in html  # Children also see what their component gets.


def test_the_name_may_be_a_variable():
    source = "{% component name with title='x' %}{% endcomponent %}"
    assert "<h2>x</h2>" in render(source, name="basecoat_admin/components/card.html")


@pytest.mark.parametrize(
    "source",
    [
        "{% component %}{% endcomponent %}",
        '{% component "a.html" with %}{% endcomponent %}',
        '{% component "a.html" title="x" %}{% endcomponent %}',
        "{% capture name %}{% endcapture %}",
        "{% capture %}{% endcapture %}",
    ],
)
def test_wrong_tags(source):
    with pytest.raises(TemplateSyntaxError):
        render(source)


def test_component_class(rf):
    @register_component
    class Greeting(BaseComponent):
        def get_context_data(self, **kwargs):
            return {"title": f"{kwargs['greeting']} {self.request.path}"}

    html = render(
        '{% component "basecoat_admin/components/card.html" with component_class="Greeting" '
        'greeting="Hello" %}'
        "{% endcomponent %}",
        request=rf.get("/here/"),
    )
    assert "<h2>Hello /here/</h2>" in html
    with pytest.raises(LookupError, match="Missing"):
        component("card", "with component_class='Missing'")

    def other():
        class Greeting(BaseComponent):
            pass

        return Greeting

    with pytest.raises(ValueError, match="Greeting"):
        register_component(other())


def test_capture():
    assert render("{% capture as x %}<b>{% endcapture %}|{{ x }}") == "<b>|<b>"
    assert render("{% capture as x silent %}<b>{% endcapture %}|{{ x }}") == "|<b>"


# The components


def test_button():
    assert (
        component("button", "", "Save")
        == '<button type="button" class="btn" data-variant="primary">Save</button>'
    )
    html = component(
        "button", "with href='/x/' variant='default' size='sm' attrs=attrs", "Go", attrs={"data-x": 1}
    )
    assert html == '<a href="/x/" class="btn" data-variant="outline" data-size="sm" data-x="1">Go</a>'
    assert 'type="submit"' in component("button", "with submit=1 variant='danger'")
    assert 'data-variant="destructive"' in component("button", "with submit=1 variant='danger'")


def test_attributes_with_the_value_zero():
    attrs = {"tabindex": 0, "a": None, "b": False, "c": True}
    html = component("button", "with attrs=attrs", "x", attrs=attrs)
    assert ' tabindex="0" c=""' in html
    assert ' a="' not in html
    assert ' b="' not in html


def test_progress():
    html = component("progress", "with title='Disk' value=42.5 color='warning'")
    assert 'aria-valuenow="42.5" aria-label="Disk"' in html
    assert '<rect width="42.5%" height="100%" data-tone="warning"/>' in html
    items = [
        {"title": "A", "value": 70},
        {"title": "B", "value": 50, "color": "danger"},
        {"title": "C", "value": -1},
    ]
    html = component("progress", "with items=items", items=items)
    assert 'aria-label="A 70%, B 30%, C 0%"' in html
    assert '<rect x="70.0%" width="30.0%" height="100%" data-tone="destructive">' in html


def test_progress_in_a_language_with_decimal_commas(settings):
    settings.LANGUAGE_CODE = "de"
    assert 'width="42.5%"' in component("progress", "with value=42.5")


def test_tracker_and_navigation():
    html = component(
        "tracker", "with data=data", data=[{"color": "success", "tooltip": "Fine"}, {"href": "/x/"}]
    )
    assert (
        '<span class="tracker-item" data-tone="success" title="Fine"><span class="sr-only">Fine</span></span>'
        in html
    )
    assert '<a href="/x/" class="tracker-item" data-tone="secondary">' in html
    html = component("navigation", "with items=items", items=[{"title": "A", "link": "/a/", "active": True}])
    assert '<a href="/a/" aria-current="page">A</a>' in html
    assert component("navigation") == ""


def test_other_components():
    assert "<svg" in component("icon", "", " star ")
    assert 'target="_blank" rel="noopener"' in component("link", "with href='/x/' external=1", "x")
    assert 'aria-orientation="vertical"' in component("separator", "with vertical=1")
    assert component("text", "with class='mb-2'", "x") == '<p class="component-text mb-2">x</p>'
    assert component("title", "", "x") == '<div class="component-title">x</div>'
    assert component("container", "", "x") == '<div class="mx-auto">x</div>'
    assert component("flex", "with col=1", "x") == '<div class="flex flex-col">x</div>'


def chart_attribute(html: str, name: str) -> dict:
    import html as markup

    return json.loads(markup.unescape(html.split(f' {name}="')[1].split('"')[0]))


def test_chart():
    data = {
        "labels": [date(2026, 1, 2), "<b>"],
        "datasets": [
            {"label": "Sold", "data": [Decimal("1.5"), None], "suffixYAxis": "kg"},
            {"label": "Range", "data": [[1, 9]]},
        ],
    }
    html = component("chart/line", "with data=data label='Sales' height=200", data=data)
    assert 'data-type="line"' in html
    assert 'aria-label="Sales"' in html
    assert 'data-height="200"' in html
    assert chart_attribute(html, "data-chart")["datasets"][0]["data"] == ["1.5", None]
    assert chart_attribute(html, "data-options") == {}
    assert '<tr><th scope="row">Jan. 2, 2026</th><td>1.5 kg</td><td>1 – 9 kg</td></tr>' in html
    assert '<tr><th scope="row">&lt;b&gt;</th><td>–</td><td>–</td></tr>' in html
    # As text
    text = json.dumps({"labels": ["A"], "datasets": [{"label": "x", "data": [3]}]})
    html = component("chart/bar", "with data=data options=options", data=text, options='{"indexAxis": "y"}')
    assert chart_attribute(html, "data-options") == {"indexAxis": "y"}
    assert "<td>3</td>" in html
    assert "No data" in component("chart/bar", "with data=''")


def test_chart_of_points():
    data = {
        "datasets": [
            {"label": "Sold", "data": [{"x": "May", "y": 3}, {"x": "June", "y": 0}]},
            {"label": "Lost", "data": [{"x": "July", "y": 1}, {"x": "May", "y": 2}]},
        ]
    }
    html = component("chart/bar", "with data=data", data=data)
    assert '<tr><th scope="row">May</th><td>3</td><td>2</td></tr>' in html
    assert '<tr><th scope="row">June</th><td>0</td><td>–</td></tr>' in html
    assert '<tr><th scope="row">July</th><td>–</td><td>1</td></tr>' in html
    assert "No data" in component("chart/bar", "with data=data", data={"datasets": [{"data": [1, 2]}]})


def rows(data, options=None):
    html = component("chart/bar", "with data=data options=options", data=data, options=options or {})
    return re.findall(r'<tr><th scope="row">(.*?)</th><td>(.*?)</td></tr>', html)


def test_chart_with_points_in_other_forms():
    expected = [("May", "3"), ("June", "4")]
    parts = [{"month": "May", "sold": {"net": 3}}, {"month": "June", "sold": {"net": 4}}]
    keys = {"xAxisKey": "month", "yAxisKey": "sold.net"}
    assert rows({"datasets": [{"data": {"May": 3, "June": 4}}]}) == expected
    assert rows({"labels": ["May", "June"], "datasets": [{"data": {"June": 4, "May": 3}}]}) == expected
    assert rows({"datasets": [{"data": parts, "parsing": keys}]}) == expected
    assert rows({"datasets": [{"data": parts}]}, {"parsing": keys}) == expected
    points = [{"y": "May", "x": 3}, {"y": "June", "x": 4}]
    assert rows({"datasets": [{"data": points}]}, {"indexAxis": "y"}) == expected
    # A new place gets a label. A number that is no label is not a place.
    points = [{"x": "May", "y": 3}, {"x": "June", "y": 4}]
    assert rows({"labels": ["May"], "datasets": [{"data": points}]}) == expected
    points = [{"x": 0, "y": 3}, {"x": 7, "y": 4}]
    assert rows({"labels": ["May", "June"], "datasets": [{"data": points}]}) == expected
    # The label decides, not the order. A label may have several lines.
    points = [{"x": "June", "y": 4}, {"x": "May", "y": 3}]
    assert rows({"labels": ["May", "June"], "datasets": [{"data": points}]}) == expected
    lines = {"labels": [["May", "2026"], "June"], "datasets": [{"data": [3, 4]}]}
    assert rows(lines) == [("May 2026", "3"), ("June", "4")]
    for label in (None, "None"):
        named = {"labels": [label, "b"], "datasets": [{"data": [3, 4]}]}
        assert rows(named) == [("None", "3"), ("b", "4")]
        html = component("chart/line", "with data=data", data=named)
        assert chart_attribute(html, "data-chart")["labels"] == ["None", "b"]


def test_every_axis_of_a_chart_has_its_unit():
    datasets = [
        {"label": "Revenue", "data": [9], "suffixYAxis": "EUR"},
        {"label": "Margin", "data": [5], "yAxisID": "y1", "suffixYAxis": "%"},
        {"label": "Costs", "data": [4], "yAxisID": "y"},
        {"label": "Orders", "data": [3], "yAxisID": "y2"},
    ]
    html = component("chart/line", "with data=data", data={"labels": ["May"], "datasets": datasets})
    assert "<td>9 EUR</td><td>5 %</td><td>4 EUR</td><td>3</td>" in html


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_chart_with_numbers_that_json_does_not_have(value):
    data = {"labels": ["A", "B"], "datasets": [{"label": "x", "data": [value, (1, value)]}]}
    for given in (data, json.dumps(data)):
        html = component("chart/bar", "with data=data", data=given)
        assert chart_attribute(html, "data-chart")["datasets"][0]["data"] == [None, [1, None]]
        assert "NaN" not in html
        assert "Infinity" not in html
        assert '<tr><th scope="row">A</th><td>–</td></tr>' in html


# Pages


def test_dashboard(admin, configure):
    configure(DASHBOARD_CALLBACK="example.dashboard.dashboard")
    html = admin.get("/admin/").text
    assert "Revenue by week" in html
    assert "€ 0" in html
    configure(DASHBOARD_CALLBACK=None)
    assert "Revenue by week" not in admin.get("/admin/").text


def test_own_page_of_a_model(client, admin, django_user_model):
    response = admin.get("/admin/shop/order/report/")
    assert "<h1>Report</h1>" in response.text
    assert response.context["opts"].model_name == "order"
    assert response.wsgi_request.current_app == "admin"
    clerk = django_user_model.objects.create_user("clerk", is_staff=True)
    client.force_login(clerk)
    assert client.get("/admin/shop/order/report/").status_code == 403
    clerk.user_permissions.add(Permission.objects.get(codename="view_order"))
    assert client.get("/admin/shop/order/report/").status_code == 200


def test_own_page_needs_a_place(rf):
    class Lost(ModelAdminViewMixin, View):
        pass

    with pytest.raises(TypeError, match="admin_site"):
        Lost.as_view()(rf.get("/"))
