# Actions

Django's `actions` for selected rows work as always. The base class `basecoat_admin.admin.ModelAdmin` adds four more places:

| Option | Place | The method gets |
|---|---|---|
| `actions_list` | Above a list | `request` |
| `actions_row` | On every row of a list | `request, object_id` |
| `actions_detail` | Above the form of an object | `request, object_id` |
| `actions_submit_line` | Next to "Save" | `request, obj`, after the object is saved |

```python
from django.contrib import messages

from basecoat_admin.admin import ModelAdmin
from basecoat_admin.decorators import action
from basecoat_admin.enums import ActionVariant


class OrderAdmin(ModelAdmin):
    actions_list = ["export", {"title": "More", "icon": "ellipsis", "items": ["export_open"]}]
    actions_row = ["mark_paid"]
    actions_detail = ["mark_paid"]

    @action(description="Export", icon="download")
    def export(self, request): ...

    @action(description="Orders to send", url_path="export-to-send")
    def export_open(self, request): ...

    @action(description="Mark as paid", icon="circle-check", permissions=["change"], post=True)
    def mark_paid(self, request, object_id):
        Order.objects.filter(pk=object_id).update(status="paid")
        self.message_user(request, "The order is paid.", messages.SUCCESS)
```

An action may return a response, such as a redirect or a file. If it returns nothing, the user goes back to the page where
it was started. What an action next to Save returns is not used.

A dictionary with `title`, `items` and optionally `icon` and `variant` makes a menu.

## The decorator

| Argument | Meaning |
|---|---|
| `description` | Text of the button |
| `icon` | Name of a Lucide icon |
| `variant` | `ActionVariant.DEFAULT`, `PRIMARY`, `SUCCESS`, `INFO`, `WARNING` or `DANGER` |
| `permissions` | Who may use it, see below |
| `post` | The button sends a protected form instead of following a link |
| `dialog` | Asks first, see below |
| `url_path` | Last part of the address. Otherwise the name of the method |
| `attrs` | More HTML attributes, such as `{"target": "_blank"}` |
| `extra_options` | `{"display_in_dropdown": False}` shows a row action as a button instead of in the menu of the row |

**Use `post=True` or a dialog for everything that changes data.** A plain action is a link: a page elsewhere could make a
signed-in user follow it.

`actions_list_hide_default` and `actions_detail_hide_default` hide Django's own buttons at the same place.

## Permissions

Each entry of `permissions` has to hold. It is one of:

- the name of a method: `"change"` stands for `has_change_permission`, and `"payable"` for your own
  `has_payable_permission(self, request, obj=None)`. `has_add_permission` gets no object, as in Django;
- the name of a permission: `"shop.refund_order"`.

An action without `permissions` is for everyone who may view or change the model. Buttons next to Save are only for those who
may change the object.

For Django's own `actions`, where the decorator works too, Django checks them: only names of methods, of which one has to hold.

Permissions are checked when the button is shown and again when the action runs. For the buttons on rows they are checked without
an object, so that a list costs no query per row; when the action runs, `obj` is there. The buttons on rows are named after
the object: if its `__str__` uses a relation, add this to `list_select_related`.

## Dialogs

```python
from django import forms

from basecoat_admin.forms import BaseDialogForm


class SendForm(BaseDialogForm):
    tracking_code = forms.CharField(max_length=40)


class OrderAdmin(ModelAdmin):
    actions_detail = ["send", "cancel"]

    @action(
        description="Send",
        permissions=["change"],
        dialog={"title": "Send the order", "form_class": SendForm, "form_submit_text": "Send"},
    )
    def send(self, request, form, object_id):
        code = form.cleaned_data["tracking_code"]
        ...

    @action(
        description="Cancel",
        permissions=["change"],
        variant=ActionVariant.DANGER,
        dialog={"title": "Cancel the order?", "description": "The customer gets a message."},
    )
    def cancel(self, request, form, object_id): ...
```

| Key | Meaning |
|---|---|
| `title`, `description` | Texts of the dialog |
| `form_class` | A subclass of `BaseDialogForm`. Without it the dialog only asks for confirmation |
| `form_submit_text` | Text of the button |
| `variant` | An `ActionVariant` for the button |

The method gets the valid form after the request. The form knows `self.request` and `self.object_id`, and may have files.
`form_before_template` and `form_after_template` place more content around the fields, with the context from
`get_before_template_context` and `get_after_template_context`.

Without JavaScript, and for forms whose widgets need scripts, the same address shows the form as a page.

## Changing them for a request

`get_actions_list(request)`, `get_actions_row(request)`, `get_actions_detail(request, obj)` and
`get_actions_submit_line(request, obj)` return the prepared actions. Extend them to leave some out. An action that is only
hidden this way can still be called by its address, so use `permissions` to protect it.
