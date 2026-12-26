"""Filters with form fields, for `list_filter`.

They share one form with a button, so several can be set at once, and they mix with Django's own filters.
"""

from .choices import (
    AllValuesCheckboxFilter,
    AutocompleteSelectFilter,
    AutocompleteSelectMultipleFilter,
    BooleanRadioFilter,
    CheckboxFilter,
    ChoicesCheckboxFilter,
    ChoicesDropdownFilter,
    ChoicesRadioFilter,
    DropdownFilter,
    MultipleChoicesDropdownFilter,
    MultipleDropdownFilter,
    MultipleRelatedDropdownFilter,
    RadioFilter,
    RelatedCheckboxFilter,
    RelatedDropdownFilter,
)
from .ranges import (
    RangeDateFilter,
    RangeDateTimeFilter,
    RangeNumericFilter,
    RangeNumericListFilter,
    SingleNumericFilter,
    SliderNumericFilter,
)
from .text import FieldTextFilter, TextFilter

__all__ = [
    "AllValuesCheckboxFilter",
    "AutocompleteSelectFilter",
    "AutocompleteSelectMultipleFilter",
    "BooleanRadioFilter",
    "CheckboxFilter",
    "ChoicesCheckboxFilter",
    "ChoicesDropdownFilter",
    "ChoicesRadioFilter",
    "DropdownFilter",
    "FieldTextFilter",
    "MultipleChoicesDropdownFilter",
    "MultipleDropdownFilter",
    "MultipleRelatedDropdownFilter",
    "RadioFilter",
    "RangeDateFilter",
    "RangeDateTimeFilter",
    "RangeNumericFilter",
    "RangeNumericListFilter",
    "RelatedCheckboxFilter",
    "RelatedDropdownFilter",
    "SingleNumericFilter",
    "SliderNumericFilter",
    "TextFilter",
]
