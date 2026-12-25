"""For the project's own pages inside the admin."""

from typing import Any

from django.contrib.admin import AdminSite, ModelAdmin
from django.contrib.auth.mixins import PermissionRequiredMixin
from django.http import HttpRequest


class ModelAdminViewMixin(PermissionRequiredMixin):
    """A class-based view with the frame of the admin around it.

    `custom_urls` of a model admin gives it `model_admin`, `SITE_VIEWS` gives it `admin_site`.
    `permission_required` has to be set, as for Django's own mixin.
    """

    title: Any = None
    model_admin: ModelAdmin | None = None
    admin_site: AdminSite | None = None

    def setup(self, request: HttpRequest, *args: Any, **kwargs: Any) -> None:
        super().setup(request, *args, **kwargs)
        self.model_admin = kwargs.get("model_admin", self.model_admin)
        if self.model_admin:
            self.admin_site = self.model_admin.admin_site
        if self.admin_site is None:
            raise TypeError(f"{type(self).__name__} needs model_admin or admin_site.")
        request.current_app = self.admin_site.name

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = {**self.admin_site.each_context(self.request), "title": self.title}
        if self.model_admin:
            context |= {"model_admin": self.model_admin, "opts": self.model_admin.opts}
        return super().get_context_data(**{**context, **kwargs})
