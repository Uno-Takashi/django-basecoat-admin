"""Template tags with a body: `component` and `capture`."""

from typing import Any

from django.template import Context, Node, NodeList, TemplateSyntaxError
from django.template.base import FilterExpression, Parser, Token, token_kwargs

from ..compat import CSP_NONCE_KEY
from ..components import get_component

# What a component gets from the page without being passed.
SHARED = ("request", "user", "perms", "csrf_token", CSP_NONCE_KEY)


class ComponentNode(Node):
    child_nodelists = ("nodelist",)

    def __init__(
        self,
        name: FilterExpression,
        nodelist: NodeList,
        values: dict[str, FilterExpression],
        include_context: bool,
    ) -> None:
        self.name = name
        self.nodelist = nodelist
        self.values = values
        self.include_context = include_context

    def render(self, context: Context) -> str:
        values: dict[str, Any] = {key: value.resolve(context) for key, value in self.values.items()}
        if name := values.get("component_class"):
            values = get_component(name)(context.get("request")).get_context_data(**values)
        with context.push(values):
            children = self.nodelist.render(context)
        if children.strip():
            values["children"] = children
        shared = (
            context.flatten() if self.include_context else {k: context[k] for k in SHARED if k in context}
        )
        template = context.template.engine.get_template(self.name.resolve(context))
        return template.render(context.new({**shared, **values}))


def do_component(parser: Parser, token: Token) -> ComponentNode:
    """`{% component "template.html" with key=value include_context %}children{% endcomponent %}`"""
    tag, *bits = token.split_contents()
    if not bits:
        raise TemplateSyntaxError(f"{tag!r} needs the name of a template.")
    name, *bits = bits
    values: dict[str, FilterExpression] = {}
    include_context = False
    while bits:
        option = bits.pop(0)
        if option == "with" and not values:
            values = token_kwargs(bits, parser)
            if not values:
                raise TemplateSyntaxError(f'"with" in {tag!r} needs at least one key=value.')
        elif option == "include_context":
            include_context = True
        else:
            raise TemplateSyntaxError(f"{tag!r} does not know {option!r}.")
    nodelist = parser.parse(("endcomponent",))
    parser.delete_first_token()
    return ComponentNode(parser.compile_filter(name), nodelist, values, include_context)


class CaptureNode(Node):
    child_nodelists = ("nodelist",)

    def __init__(self, nodelist: NodeList, name: str | None, silent: bool) -> None:
        self.nodelist = nodelist
        self.name = name
        self.silent = silent

    def render(self, context: Context) -> str:
        output = self.nodelist.render(context)
        if self.name:
            context[self.name] = output
        return "" if self.silent else output


def do_capture(parser: Parser, token: Token) -> CaptureNode:
    """`{% capture as name silent %}...{% endcapture %}` keeps the output for a later tag."""
    match token.split_contents()[1:]:
        case ["as", name]:
            silent = False
        case ["as", name, "silent"]:
            silent = True
        case []:
            name, silent = None, False
        case _:
            raise TemplateSyntaxError("Use {% capture as name %} or {% capture as name silent %}.")
    nodelist = parser.parse(("endcapture",))
    parser.delete_first_token()
    return CaptureNode(nodelist, name, silent)
