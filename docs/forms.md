# Forms, inlines and widgets

The options on this page need the base classes from `basecoat_admin.admin`. The look does not: fields and widgets of plain
Django admin classes are styled as they are.

## Forms

```python
from basecoat_admin.admin import ModelAdmin


class OrderAdmin(ModelAdmin):
    warn_unsaved_form = True
    conditional_fields = {
        "tracking_code": "status == 'sent' || express",
        "cancel_reason": "status == 'cancelled'",
    }
    fieldsets = [
        (None, {"fields": ["number", "status", "express", "cancel_reason"]}),
        ("Delivery", {"classes": ["tab"], "fields": ["due", "tracking_code"]}),
        ("Notes", {"classes": ["tab"], "fields": ["note"]}),
    ]
```

| Option | Default | Meaning |
|---|---|---|
| `compressed_fields` | `False` | Labels beside the fields, with less space between them |
| `conditional_fields` | `{}` | Shows a field only while a condition holds |
| `warn_unsaved_form` | `False` | Asks before leaving a page with changes |
| `readonly_preprocess_fields` | `{}` | A function, or its dotted path, for the value of a read-only field |
| `change_form_before_template`, `change_form_after_template` | `None` | Templates inside the form, before and after its fields |
| `change_form_outer_before_template`, `change_form_outer_after_template` | `None` | Templates outside the form |

Fieldsets with the class `tab` share one card and become its tabs. Django's classes `collapse` and `wide` work as usual.

### Conditional fields

A condition compares fields with values: `==`, `!=`, `<`, `<=`, `>`, `>=`, combined with `&&`, `||`, `!` and
parentheses. The name of a field alone asks whether it is filled in or checked. `manage.py check` reports mistakes.

A hidden field is still sent and still validated. It should not be required, and the model or the form has to decide what a
value means that no longer applies.

## Inlines

`TabularInline`, `StackedInline`, `GenericTabularInline` and `GenericStackedInline` have these options:

| Option | Default | Meaning |
|---|---|---|
| `tab` | `False` | The inline gets a tab next to the form |
| `collapsible` | `False` | Folds the objects of a stacked inline |
| `ordering_field` | `None` | A number field. Rows can be dragged |
| `hide_ordering_field` | `False` | Hides this field |
| `per_page` | `None` | Shows the objects in pages. Save before going to another page |
| `show_count` | `False` | A badge with the number of objects, or with the result of `get_count(request, obj)` |
| `show_title` | `True` | The text of each object |
| `readonly_preprocess_fields` | `{}` | As for forms |

`get_count_variant(request, obj)` returns the colour of the badge.

- Rows that are dragged exchange their numbers, so the objects on other pages keep theirs. Each needs a number of its own, and
  the field must not be `unique`. New rows go to the end; they can be moved once they are saved.
- With `per_page`, "Save as new" copies only the objects of the open page.

### Without a foreign key

```python
from basecoat_admin.contrib.inlines.admin import NonrelatedTabularInline


class SubscriptionInline(NonrelatedTabularInline):
    model = Subscription

    def get_form_queryset(self, customer):
        return Subscription.objects.filter(email=customer.email)

    def save_new_instance(self, customer, subscription):
        subscription.email = customer.email
```

`save_new_instance` connects a new object. It is saved afterwards. `NonrelatedStackedInline` is the other form.
Limit `get_form_queryset` with filters. A slice limits only what is shown, not what can be changed.

## Widgets

They are ordinary widgets for `Meta.widgets` or `formfield_overrides`, also outside the classes of the theme.

```python
from django import forms

from basecoat_admin.contrib.forms.widgets import ArrayWidget
from basecoat_admin.widgets import AdminPrefixSuffixInputWidget, BooleanSwitchWidget


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = "__all__"
        widgets = {
            "price": AdminPrefixSuffixInputWidget({"prefix": "€", "inputmode": "decimal"}),
            "is_digital": BooleanSwitchWidget,
            "tags": ArrayWidget(as_json=True),
        }
```

| Widget | |
|---|---|
| `BooleanSwitchWidget` | A switch instead of a checkbox |
| `AdminRadioCardsWidget` | Radio buttons as cards |
| `AdminColorInputWidget` | The colour picker of the browser. A field that may be empty has a box for "No colour" |
| `AdminExpandableTextareaWidget` | Grows with its content |
| `AdminPrefixSuffixInputWidget` | Fixed text or icons beside the field: `prefix`, `suffix`, `prefix_icon`, `suffix_icon` |
| `AdminTextInputWidget` | The usual text field, for code that names it |
| `ArrayWidget` | A list of values, for an `ArrayField` of PostgreSQL. With `as_json=True` for a list in a `JSONField`. `ArrayWidget(forms.NumberInput, as_json=True)` keeps numbers as numbers, `ArrayWidget(choices=[...])` offers choices |

In own templates, show an `ArrayWidget` for an `ArrayField` with `{{ form.tags|styled }}`. Django joins the values of this
field with commas, and only the filter knows the values themselves.
