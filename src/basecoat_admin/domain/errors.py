"""Errors the domain raises for invalid input."""


class ThemeError(ValueError):
    """A theme setting is not usable, for example something that is not a colour."""


class ConditionError(ValueError):
    """An expression of `conditional_fields` cannot be read."""
