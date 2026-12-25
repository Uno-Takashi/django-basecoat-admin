# Limits

What is not included, and what to use instead.

| Not included | Instead |
|---|---|
| Styles for other packages (`import_export`, `guardian`, `simple_history`, `reversion`, `hijack`, `constance`, `waffle`, `location_field`) | They work with the general styles as far as they use Django's templates. None of them was tested |
| Nested inlines | – |
| Lists of other objects on a form | An inline, or a [section](lists.md#content-below-a-row) of the list |
| Templates for django-crispy-forms | – |
| Filters above a list | `list_filter_sheet = False` places them beside it |
| A format for the values of a column | Format the value in the method |
| An editor for formatted text | The widget of an editor package |
| Widgets for passwords with a button to show them, for Select2 and for JSON schemas | Django's `autocomplete_fields` are styled |
| Autocomplete fields for own forms | – |
| Pages and stored results in the command search | It shows 20 records per model and 100 in all |

The stylesheet contains only a [small set of layout classes](components.md#classes-for-the-arrangement). Browsers older
than those in [Installation](installation.md#requirements) are not supported.
