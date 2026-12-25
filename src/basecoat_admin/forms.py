from typing import Any

from django import forms
from django.contrib.admin.forms import AdminAuthenticationForm
from django.http import HttpRequest
from django.template.loader import render_to_string


class AuthenticationForm(AdminAuthenticationForm):
    """The login form. Subclass it and set `LOGIN["form"]` to change it."""


class BaseDialogForm(forms.Form):
    """The form in the dialog of an action. Without fields the dialog is a confirmation."""

    form_before_template: str | None = None
    form_after_template: str | None = None

    def __init__(
        self,
        *args: Any,
        request: HttpRequest | None = None,
        object_id: str | None = None,
        **kwargs: Any,
    ) -> None:
        self.request = request
        self.object_id = object_id
        super().__init__(*args, **kwargs)

    def get_before_template_context(self, request: HttpRequest, object_id: str | None) -> dict[str, Any]:
        return {}

    def get_after_template_context(self, request: HttpRequest, object_id: str | None) -> dict[str, Any]:
        return {}

    def render_before_template(self) -> str:
        if not self.form_before_template:
            return ""
        context = self.get_before_template_context(self.request, self.object_id)
        return render_to_string(self.form_before_template, context, self.request)

    def render_after_template(self) -> str:
        if not self.form_after_template:
            return ""
        context = self.get_after_template_context(self.request, self.object_id)
        return render_to_string(self.form_after_template, context, self.request)
