from collections.abc import Callable
from typing import Any

from django.contrib.admin import AdminSite
from django.contrib.auth.decorators import login_not_required
from django.contrib.auth.views import RedirectURLMixin
from django.http import HttpRequest, HttpResponse, HttpResponseBase
from django.template.response import TemplateResponse
from django.urls import URLPattern, URLResolver, path, reverse
from django.utils.cache import patch_cache_control, patch_vary_headers
from django.utils.decorators import method_decorator
from django.utils.functional import cached_property
from django.utils.module_loading import import_string

from .adapters.catalogue import SiteCatalogue
from .adapters.settings import SETTINGS_NAME, get_config
from .adapters.theme import page_look, theme_css
from .adapters.values import RequestValues
from .application.search import SearchAdmin
from .application.shell import Shell
from .domain.labels import tone
from .domain.navigation import Location
from .domain.theme import css_version

ONE_YEAR = 365 * 24 * 60 * 60


class BasecoatAdminSite(AdminSite):
    """The admin site that reads the `BASECOAT_ADMIN` setting. Subclasses may use another setting."""

    settings_name = SETTINGS_NAME

    @cached_property
    def login_form(self) -> type:
        from .forms import AuthenticationForm

        form = get_config(self.settings_name)["LOGIN"]["form"]
        return import_string(form) if form else AuthenticationForm

    # Addresses

    def get_urls(self) -> list[URLResolver | URLPattern]:
        return [
            path("basecoat/theme.css", self.theme_css, name="basecoat_theme"),
            path("basecoat/search/", self.admin_view(self.search), name="basecoat_search"),
            *self._site_views(),
            *super().get_urls(),
        ]

    def _site_views(self) -> list[URLPattern]:
        return [
            path(route, self.admin_view(import_string(view).as_view(admin_site=self)), name=name)
            for route, name, view in get_config(self.settings_name)["SITE_VIEWS"] or ()
        ]

    # Views

    @method_decorator(login_not_required)
    def theme_css(self, request: HttpRequest) -> HttpResponse:
        """The colours from the settings. Public, because the login page needs it."""
        css = theme_css(self.settings_name, RequestValues(request))
        response = HttpResponse(css, content_type="text/css; charset=utf-8")
        if request.GET.get("v") == css_version(css):
            patch_cache_control(response, private=True, max_age=ONE_YEAR, immutable=True)
        else:
            patch_cache_control(response, private=True, no_cache=True)
        patch_vary_headers(response, ["Cookie"])
        return response

    def search(self, request: HttpRequest) -> HttpResponse:
        """Results of the command search, as options for the list in the dialog."""
        config = get_config(self.settings_name)["COMMAND"]
        search = SearchAdmin(SiteCatalogue(self, request), RequestValues(request))
        results = search(
            request.GET.get("s", ""),
            search_models=config["search_models"],
            callback=config["search_callback"],
        )
        response = TemplateResponse(
            request, "basecoat_admin/helpers/command_results.html", {"results": results}
        )
        patch_cache_control(response, private=True, no_store=True)
        return response

    def index(self, request: HttpRequest, extra_context: dict[str, Any] | None = None) -> TemplateResponse:
        response = super().index(request, extra_context)
        if callback := get_config(self.settings_name)["DASHBOARD_CALLBACK"]:
            function: Callable = import_string(callback) if isinstance(callback, str) else callback
            response.context_data = function(request, response.context_data)
        return response

    @method_decorator(login_not_required)
    def login(self, request: HttpRequest, extra_context: dict[str, Any] | None = None) -> HttpResponseBase:
        target = get_config(self.settings_name)["LOGIN"]["redirect_after"]
        if target and RedirectURLMixin.redirect_field_name not in request.GET:
            extra_context = {
                "next": str(RequestValues(request).resolve(target)),
                "app_path": request.get_full_path(),
                **(extra_context or {}),
            }
        return super().login(request, extra_context)

    # Context

    def each_context(self, request: HttpRequest) -> dict[str, Any]:
        config = get_config(self.settings_name)
        values = RequestValues(request)
        context = super().each_context(request)
        context |= {
            "basecoat": True,
            **page_look(self.settings_name, values),
            **self._identity(config, values),
            **self._features(config, values),
            **self._menus(config, values, permitted=context["has_permission"]),
        }
        if callback := config["GLOBAL_CALLBACK"]:
            context |= values.resolve(callback) or {}
        return context

    def _identity(self, config: dict[str, Any], values: RequestValues) -> dict[str, Any]:
        """What the site is called and how it is recognized."""
        resolve = values.resolve
        identity = {
            "site_subheader": resolve(config["SITE_SUBHEADER"]),
            "site_version": resolve(config["SITE_VERSION"]),
            "site_symbol": resolve(config["SITE_SYMBOL"]),
            "site_logo": self._image(config["SITE_LOGO"], values),
            "site_icon": self._image(config["SITE_ICON"], values),
            "site_favicons": self._favicons(config["SITE_FAVICONS"], values),
            "login_image": resolve(config["LOGIN"]["image"]),
            "environment": self._environment(resolve(config["ENVIRONMENT"])),
            "environment_title_prefix": resolve(config["ENVIRONMENT_TITLE_PREFIX"]),
        }
        for key in ("site_title", "site_header"):
            if (value := resolve(config[key.upper()])) is not None:
                identity[key] = value
        if config["SITE_URL"] != "/":
            identity["site_url"] = resolve(config["SITE_URL"])
        return identity

    def _features(self, config: dict[str, Any], values: RequestValues) -> dict[str, Any]:
        """What the pages show, and the project's own files."""
        resolve = values.resolve
        return {
            "show_history": resolve(config["SHOW_HISTORY"]),
            "show_view_on_site": resolve(config["SHOW_VIEW_ON_SITE"]),
            "show_back_button": resolve(config["SHOW_BACK_BUTTON"]),
            "show_languages": resolve(config["SHOW_LANGUAGES"]),
            "language_flags": resolve(config["LANGUAGE_FLAGS"]) or {},
            "languages_list": resolve(config["LANGUAGES"]["navigation"]),
            "languages_action": resolve(config["LANGUAGES"]["action"]),
            "command_show_history": resolve(config["COMMAND"]["show_history"]),
            "sidebar_show_search": resolve(config["SIDEBAR"]["show_search"]),
            "sidebar_show_all_applications": resolve(config["SIDEBAR"]["show_all_applications"]),
            "styles": self._files(config["STYLES"], values),
            "scripts": self._files(config["SCRIPTS"], values),
        }

    def _menus(self, config: dict[str, Any], values: RequestValues, *, permitted: bool) -> dict[str, Any]:
        """The links around the content. Without permission only the public ones."""
        request = values.request
        here = Location(request.path, dict(request.GET.lists()))
        shell = Shell(values, here, index=reverse("admin:index", current_app=self.name))
        tabs = shell.tabs(config["TABS"]) if permitted else ()
        navigation = shell.navigation(config["SIDEBAR"]["navigation"], tabs) if permitted else ()
        return {
            "site_dropdown": shell.links(config["SITE_DROPDOWN"]),
            "account_links": shell.links(config["ACCOUNT"]["navigation"]) if permitted else (),
            "tab_groups": tabs,
            "sidebar_navigation": navigation,
        }

    @staticmethod
    def _files(setting: Any, values: RequestValues) -> list[Any]:
        files, inside = values.open(setting)
        return [inside.resolve(file) for file in files or ()]

    @staticmethod
    def _favicons(setting: Any, values: RequestValues) -> list[dict[str, Any]]:
        icons, inside = values.open(setting)
        return [{**icon, "href": inside.resolve(icon["href"])} for icon in icons or ()]

    @staticmethod
    def _image(setting: Any, values: RequestValues) -> dict[str, Any] | None:
        """One image, or one per mode."""
        light, inside = values.open(setting)
        dark = None
        if isinstance(light, dict):
            light, dark = (inside.resolve(light.get(mode)) for mode in ("light", "dark"))
        if not (light or dark):
            return None
        return {"light": light or dark, "dark": dark if light else None}

    @staticmethod
    def _environment(value: Any) -> dict[str, Any] | None:
        """`"Production"`, or `("Production", "danger")`."""
        if not value:
            return None
        title, color = value if isinstance(value, list | tuple) else (value, None)
        return {"title": title, "tone": tone(color)}
