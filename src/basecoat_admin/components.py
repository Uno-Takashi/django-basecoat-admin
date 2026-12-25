"""Components with their own data, for `{% component "..." with component_class="Name" %}`."""

from typing import Any, TypeVar

from django.http import HttpRequest


class BaseComponent:
    """`get_context_data` receives what the template passes and returns what the component's template gets."""

    def __init__(self, request: HttpRequest | None) -> None:
        self.request = request

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        return kwargs


Component = TypeVar("Component", bound=type[BaseComponent])
_registry: dict[str, type[BaseComponent]] = {}


def register_component(component: Component) -> Component:
    name = component.__name__
    known = _registry.setdefault(name, component)
    if (known.__module__, known.__qualname__) != (component.__module__, component.__qualname__):
        raise ValueError(f"There are two components with the name {name!r}: {known} and {component}.")
    return component


def get_component(name: str) -> type[BaseComponent]:
    try:
        return _registry[name]
    except KeyError:
        raise LookupError(f"No component {name!r} is registered.") from None
