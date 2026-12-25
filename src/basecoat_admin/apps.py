from django.apps import AppConfig, apps
from django.core import checks
from django.utils.translation import gettext_lazy as _


class BasicAppConfig(AppConfig):
    """The theme without replacing the default admin site, for projects with an own `AdminSite`."""

    name = "basecoat_admin"
    verbose_name = _("Basecoat admin")
    default = False

    def ready(self) -> None:
        from .checks import check_installation, check_settings

        checks.register(check_installation, checks.Tags.admin)
        checks.register(check_settings, checks.Tags.admin)


class BasecoatAdminConfig(BasicAppConfig):
    default = True

    def ready(self) -> None:
        super().ready()
        # The default site is created on first use from this path. A project that chose its own is left alone.
        try:
            admin_config = apps.get_app_config("admin")
        except LookupError:
            return  # Reported by the system check.
        if admin_config.default_site == "django.contrib.admin.sites.AdminSite":
            admin_config.default_site = "basecoat_admin.sites.BasecoatAdminSite"
