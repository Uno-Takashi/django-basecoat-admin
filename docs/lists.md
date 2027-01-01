# Lists and filters

All options on this page need the base class `basecoat_admin.admin.ModelAdmin`. The look does not.

## Cells

`basecoat_admin.decorators.display` is Django's `display` with four more ways to show a value. It also works for read-only
fields in forms.

```python
from basecoat_admin.admin import ModelAdmin
from basecoat_admin.decorators import display


class CustomerAdmin(ModelAdmin):
    list_display = ["show_name", "show_status", "show_orders", "show_photo"]

    @display(description="Customer", header=True, ordering="name")
    def show_name(self, customer):
        return customer.name, customer.email, "HS"

    @display(description="Status", label={"active": "success", "blocked": "danger"})
    def show_status(self, customer):
        return customer.status, customer.get_status_display()

    @display(description="Orders", dropdown=True)
    def show_orders(self, customer):
        links = [{"title": order.number, "link": order.get_absolute_url()} for order in customer.orders.all()]
        return {"title": f"{len(links)} orders", "items": links}

    @display(description="Photo", image=True)
    def show_photo(self, customer):
        return customer.photo
```

| Argument | The method returns |
|---|---|
| `label=True`, a colour, or `{value: colour}` | The value, or the value and its text |
| `header=True` | Title and second line, then optionally initials, or `{"path": ..., "squared": ..., "borderless": ...}` for a picture |
| `dropdown=True` | `{"title": ..., "items": [{"title": ..., "link": ...}]}`, or `"content"` with finished HTML instead of `items`. Optionally `"width"` and `"max_height"` in pixels, and `"striped"` |
| `image=True` | An address, or an image field |

Use one of them at a time. `wrapper_class` puts a class around any of them. An empty value stays Django's empty value.

## Options

| Option | Default | Meaning |
|---|---|---|
| `list_sections` | `()` | Content that opens below a row |
| `list_sections_classes` | `""` | `"lg:grid-cols-2"`, 3 or 4 places the sections side by side |
| `list_before_template`, `list_after_template` | `None` | Templates before and after the table |
| `list_filter_sheet` | `True` | Filters open in a card at the side. `False` places them beside the list in windows that are at least 1280 pixels wide |
| `list_fullwidth` | `False` | Uses the whole width of the window |
| `ordering_field` | `None` | A number field. Rows can be dragged while the list is sorted by it |
| `hide_ordering_field` | `False` | Hides the column of this field |
| `show_add_link` | `True` | The button "Add" |
| `custom_urls` | `()` | Own pages, see [Components](components.md#own-pages) |

For `ordering_field`, add the field to `ordering` in the model or in the admin class. The new order is saved with the
button "Save", as with `list_editable`. Rows exchange their numbers, so each needs one of its own: number the rows of an
existing table in a migration. The field must not be `unique`, because the rows are saved one after the other.

### Content below a row

```python
from basecoat_admin.sections import TableSection, TemplateSection


class LinesSection(TableSection):
    verbose_name = "Items"
    related_name = "lines"
    fields = ["product", "quantity", "sum"]
    height = 200

    def sum(self, line):
        return line.quantity * line.price


class DeliverySection(TemplateSection):
    template_name = "shop/delivery.html"
```

A table is left out for users who may not view the related objects, if `related_name` is a relation of the model. For your own
property, and for a template, decide that in the class method `has_permission(cls, request, model_admin)`.

The template gets the object as `instance`, and what `get_context_data(request, instance)` returns.

The content is part of the page, so load what it needs with `prefetch_related`. Otherwise every row costs a query.

### Large tables

```python
from basecoat_admin.paginator import InfinitePaginator


class PaymentAdmin(ModelAdmin):
    paginator = InfinitePaginator
```

It never counts the rows. The list then has only "Previous" and "Next".

## Filters

`basecoat_admin.contrib.filters.admin` has filters with form fields. They stand in `list_filter` together with Django's own,
and are applied together with one button.

```python
from basecoat_admin.contrib.filters.admin import (
    AutocompleteSelectFilter,
    MultipleChoicesDropdownFilter,
    RangeDateFilter,
    TextFilter,
)


class NoteFilter(TextFilter):
    title = "note"
    parameter_name = "note"

    def queryset(self, request, queryset):
        if self.value() is None:
            return queryset
        return queryset.filter(note__icontains=self.value())


class OrderAdmin(ModelAdmin):
    list_filter = [
        ("status", MultipleChoicesDropdownFilter),
        ("customer", AutocompleteSelectFilter),
        ("placed", RangeDateFilter),
        NoteFilter,
        "express",
    ]
```

| For | Filters |
|---|---|
| Fields with choices | `ChoicesRadioFilter`, `ChoicesCheckboxFilter`, `ChoicesDropdownFilter`, `MultipleChoicesDropdownFilter` |
| Yes or no | `BooleanRadioFilter` |
| Relations | `RelatedCheckboxFilter`, `RelatedDropdownFilter`, `MultipleRelatedDropdownFilter` |
| Relations with many objects | `AutocompleteSelectFilter`, `AutocompleteSelectMultipleFilter`. The other admin needs `search_fields` |
| The values that occur | `AllValuesCheckboxFilter` |
| Text | `FieldTextFilter` for a field, `TextFilter` for an own query |
| Numbers | `SingleNumericFilter`, `RangeNumericFilter`, `SliderNumericFilter` |
| Dates | `RangeDateFilter`, `RangeDateTimeFilter` |
| An own query with `lookups()` | `RadioFilter`, `CheckboxFilter`, `DropdownFilter`, `MultipleDropdownFilter` |
| An annotation | `RangeNumericListFilter`, with its name as `parameter_name` |

- `value()` of `CheckboxFilter` and `MultipleDropdownFilter` is a list.
- `SliderNumericFilter` reads its ends from the data. `STEP` in a subclass sets the steps.
- What cannot be read as a number or a date filters nothing, and the field says why.
- A date without a time in `RangeDateTimeFilter` stands for the whole day.
- The last day of a `RangeDateFilter` is included, also for a field with a time.
- Filters with form fields offer no choice for "empty". Django's own filters do.
