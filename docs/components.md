# Components and own pages

## The first page

`DASHBOARD_CALLBACK` adds to the context of the first page, and a template of your project shows it:

```python
def dashboard(request, context):
    context["revenue"] = {
        "labels": ["May", "June", "July"],
        "datasets": [{"label": "Revenue", "data": [1200, 1900, 1700]}],
    }
    return context
```

```django
{# templates/admin/index.html #}
{% extends "admin/index.html" %}
{% load basecoat_admin %}

{% block dashboard %}
<div class="dashboard-section">
  {% component "basecoat_admin/components/card.html" with title="Revenue" %}
    {% component "basecoat_admin/components/chart/bar.html" with data=revenue label="Revenue by month" %}{% endcomponent %}
  {% endcomponent %}
</div>
{% endblock %}
```

The folder of this template has to be found before the one of the theme: use `DIRS` in `TEMPLATES`, or an app that stands
before `basecoat_admin`. The list of applications follows below it. To leave the list out, override the block `content`
instead.

## Using components

`{% component "template" with key=value %}content{% endcomponent %}` shows a template. The content is its `children`.
Components see only what they are given, besides the request and the user. `include_context` passes everything on.

`{% capture as name silent %}...{% endcapture %}` keeps a piece of HTML for later, for example for the foot of a card.

All templates are in `basecoat_admin/components/`:

| Component | Values |
|---|---|
| `button.html` | `href`, or `submit`, `name`, `value`, `form`; `variant`, `size`, `icon`, `title`, `attrs` |
| `card.html` | `title`, `description`, `title_icon`, `icon`, `label`, `action`, `footer`, `href`, `size`; `title_class`, `icon_class` |
| `chart/bar.html`, `chart/line.html` | `data`, `options`, `height`, `width`, `label`, `tooltip` |
| `container.html` | Centres its content, at most 1200 pixels wide |
| `flex.html` | Its content in a row, or with `col` in a column |
| `icon.html` | The name of the icon is the content |
| `link.html` | `href`, `icon`, `external` |
| `navigation.html` | `items` with `title`, `link`, `icon`, `active`; `label` |
| `progress.html` | `title`, `description`, `value`, `color`, `progress_class`; or `items` with `title`, `value`, `color` |
| `separator.html` | `vertical` |
| `table.html` | `table` with `headers`, `rows`, `empty`; `title`, `height` |
| `text.html`, `title.html` | Only their content |
| `tracker.html` | `data` with `color`, `tooltip`, `href`; `label`, `size` |

All of them take `class`, except the table. `size="small"` makes a button, a card or a tracker smaller. Colours are the names of labels: `success`, `info`, `warning`, `danger` and so on.

Icons in your own markup: `{% icon "truck" %}`.

### Charts

`data` and `options` are what [Chart.js](https://www.chartjs.org/docs/latest/) expects, as Python objects or as JSON.
Texts, grid and tooltips follow the theme, in light and in dark. Up to eight series have fixed colours of their own;
`borderColor` and `backgroundColor` in a dataset change them, for example to `"var(--primary)"`.

- `label` is the name of the chart for screen readers. Every chart also offers its numbers as a table.
- `suffixYAxis` in a dataset puts a unit behind the numbers of its axis. `displayXAxis` and `displayYAxis` hide an axis with `False`,
  and `maxTicksXLimit` limits the labels below.
- `options={"indexAxis": "y"}` lays the bars down.
- Axes of the type `time` do not work, because Chart.js needs another package for them. Use texts as labels.
- The script of Chart.js is loaded only on pages with a chart.

### Components with their own data

```python
from basecoat_admin.components import BaseComponent, register_component


@register_component
class OrderTotal(BaseComponent):
    def get_context_data(self, **kwargs):
        orders = Order.objects.filter(status=kwargs["status"])
        return {**kwargs, "children": orders.count()}
```

```django
{% component "basecoat_admin/components/title.html" with component_class="OrderTotal" status="paid" %}{% endcomponent %}
```

`self.request` is the request. The module has to be imported, for example by `admin.py`.

### Classes for the arrangement

The stylesheet is finished when you install the package, so it cannot contain every class of Tailwind. These are always
there:

| | |
|---|---|
| Grid | `grid`, `grid-cols-1` to `grid-cols-6`, `col-span-1` to `col-span-4`, `col-span-full` |
| Flex | `flex`, `flex-row`, `flex-col`, `flex-wrap`, `grow`, `shrink-0`, `items-start`, `items-center`, `items-end`, `justify-start`, `justify-center`, `justify-end`, `justify-between` |
| Space | `gap-`, `mt-`, `mb-` and `my-` with 0, 1, 2, 3, 4, 6, 8; `w-full`, `ms-auto` |
| Text | `text-xs`, `text-sm`, `text-base`, `text-lg`, `text-xl`, `text-2xl`, `text-3xl`, `font-normal`, `font-medium`, `font-semibold`, `font-bold`, `text-muted-foreground` |

`grid`, `flex-row`, `flex-col`, `grid-cols-` and `col-span-` also exist with `sm:`, `md:`, `lg:` and `xl:`. For everything
else, add a stylesheet with `STYLES`. It can use the colours of the theme, such as `var(--primary)`.

## Own pages

A class-based view with the frame of the admin:

```python
from django.views.generic import TemplateView

from basecoat_admin.views import ModelAdminViewMixin


class OrderReport(ModelAdminViewMixin, TemplateView):
    title = "Report"
    permission_required = "shop.view_order"
    template_name = "shop/report.html"
```

It belongs to a model, or to the whole site:

```python
class OrderAdmin(ModelAdmin):
    custom_urls = [("report/", "shop_order_report", OrderReport.as_view())]


BASECOAT_ADMIN = {
    "SITE_VIEWS": [("report/", "report", "shop.views.OrderReport")],
}
```

Each entry has the address, its name (`admin:shop_order_report`) and the view. `SITE_VIEWS` takes the dotted path of the
class. The template extends `admin/base_site.html` and fills the block `content`.

`permission_required` has to be set. The view is only reachable for users of the admin.
