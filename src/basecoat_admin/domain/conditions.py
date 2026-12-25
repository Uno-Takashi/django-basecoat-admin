"""The expressions of `conditional_fields`, such as `status == 'sent' && !express`.

They look like JavaScript but are never evaluated, because a strict Content Security Policy forbids that.
Python reads them: the system checks find mistakes, and the script only walks over the result.
"""

import re
from collections.abc import Iterator
from typing import Any, TypeAlias

from .errors import ConditionError

Node: TypeAlias = list[Any]
"""`["value", 5]`, `["field", "status"]`, `["!", node]` or `[operator, left, right]`"""

_TOKEN = re.compile(
    r"""\s*(?:
        (?P<number>\d+(?:\.\d+)?)
      | (?P<text>'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")
      | (?P<operator>===|!==|==|!=|<=|>=|<|>|&&|\|\||!|\(|\)|-)
      | (?P<name>[^\W\d]\w*)
    )""",
    re.VERBOSE,
)
_CONSTANTS = {"true": True, "false": False, "null": None}
_SAME = {"===": "==", "!==": "!="}
_COMPARISONS = {"==", "!=", "<", "<=", ">", ">="}


def parse_condition(expression: str) -> Node:
    """The expression as nested lists. `ConditionError` if it is not one."""
    return _Parser(expression).parse()


def condition_fields(node: Node) -> Iterator[str]:
    """The names of the fields that a condition looks at."""
    kind, *rest = node
    if kind == "field":
        yield rest[0]
    elif kind != "value":
        for part in rest:
            yield from condition_fields(part)


class _Parser:
    def __init__(self, expression: str) -> None:
        self.expression = expression
        self.tokens = list(self._read(expression))
        self.position = 0

    def _read(self, expression: str) -> Iterator[tuple[str, str]]:
        position, end = 0, len(expression.rstrip())
        while position < end:
            if not (match := _TOKEN.match(expression, position)):
                raise self._error(f"unexpected {expression[position:].strip()[0]!r}")
            position = match.end()
            yield match.lastgroup or "", match[match.lastgroup or 0]

    def _error(self, reason: str) -> ConditionError:
        return ConditionError(f"Cannot read the condition {self.expression!r}: {reason}.")

    def _next(self) -> str | None:
        """The coming operator, if it is one."""
        if self.position < len(self.tokens):
            kind, text = self.tokens[self.position]
            if kind == "operator":
                return _SAME.get(text, text)
        return None

    def _take(self, *operators: str) -> str | None:
        found = self._next()
        if found not in operators:
            return None
        self.position += 1
        return found

    def parse(self) -> Node:
        node = self._either()
        if self.position < len(self.tokens):
            raise self._error(f"unexpected {self.tokens[self.position][1]!r}")
        return node

    def _either(self) -> Node:
        node = self._both()
        while self._take("||"):
            node = ["||", node, self._both()]
        return node

    def _both(self) -> Node:
        node = self._comparison()
        while self._take("&&"):
            node = ["&&", node, self._comparison()]
        return node

    def _comparison(self) -> Node:
        node = self._value()
        if operator := self._take(*_COMPARISONS):
            return [operator, node, self._value()]
        return node

    def _value(self) -> Node:
        if self._take("!"):
            return ["!", self._value()]
        if self._take("("):
            node = self._either()
            if not self._take(")"):
                raise self._error("a ')' is missing")
            return node
        negative = bool(self._take("-"))
        if self.position >= len(self.tokens):
            raise self._error("it ends too early")
        kind, text = self.tokens[self.position]
        self.position += 1
        if kind == "number":
            number = float(text) if "." in text else int(text)
            return ["value", -number if negative else number]
        if kind == "operator" or negative:
            raise self._error(f"unexpected {text!r}")
        if kind == "text":
            return ["value", _unquote(text)]
        return ["value", _CONSTANTS[text]] if text in _CONSTANTS else ["field", text]


def _unquote(text: str) -> str:
    return re.sub(r"""\\(['"\\])""", r"\1", text[1:-1])
