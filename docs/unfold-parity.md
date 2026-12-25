# Differences from django-unfold

The reference is django-unfold 0.113.0. Its names are kept, its code and templates are not used. This page lists what is
different on purpose, and what is missing.

## Different on purpose

**In general**

- Plain `admin.ModelAdmin` classes are styled completely. Only the additional options need the classes of this package.
- No Alpine.js and no HTMX. Alpine's usual build needs `unsafe-eval`, which a strict security policy forbids.
- Icons are Lucide icons in the page instead of an icon font. Common Material Symbols names are translated.
- Colours are names such as `success` and `danger` instead of Tailwind classes.
- The stylesheet contains only a [small set of layout classes](components.md#classes-for-the-arrangement).
- `STYLE` and `TOKENS` are additional settings. `FORMS` and `SHOW_UI_WARNINGS` have no effect.

**Actions**

- `has_<name>_permission` gets the object, not its id. It is also checked for the object when the action runs, and an
  object that the queryset of the admin does not contain gives "not found".
- `post=True` sends a protected form instead of following a link.
- An action may return nothing. The user then goes back to where it was started.
- Actions next to "Save" run after the related objects are saved too.
- A dialog checks its form before it submits it. A form whose widgets need scripts opens as a page.

**Lists**

- `display` returns finished HTML, so it works in every place where Django shows a value.

**Filters**

- The button that applies them appears by itself. `list_filter_submit` is not needed.
- What cannot be read is reported at the field and does not filter.
- A range of dates for a date with time covers the whole last day.
- A dropdown for several values is a list of checkboxes.
- Choices for "empty" are left out of the filters with form fields.
- `SliderNumericFilter` has `STEP`, but not `MAX_DECIMALS`.

**Forms and inlines**

- `conditional_fields` is read in Python and never evaluated as JavaScript. It knows comparisons, `&&`, `||`, `!` and
  parentheses. Hidden fields are still submitted.
- `collapsible` is for stacked inlines only.
- New rows of an inline go to the end. They can be moved once they are saved.
- Dragging exchanges the numbers of the rows on the page, so other pages keep theirs.
- With `per_page`, "Save as new" copies the objects of the open page. The links to other pages are ordinary links.
- `ArrayWidget` has `as_json=True` for a list in a `JSONField`.

**Command search**

- At most 20 records per model and 100 in all, without pages. Results are not cached on the server.
- The history is kept for each user in the browser, with 8 entries.

**Components**

- The first page has the block `dashboard`, above the list of applications.
- Every chart has its numbers as a table, and `label` for its name. The y axis is shown unless the options hide it.
- `progress.html` lists its parts below the bar.

## Missing

| Feature | Instead |
|---|---|
| Styles for other packages (`import_export`, `guardian`, `simple_history`, `reversion`, `hijack`, `constance`, `waffle`, `location_field`) | They work with the general styles as far as they use Django's templates. None of them was tested |
| Nested inlines | – |
| Datasets on change forms | An inline, or a [section](lists.md#content-below-a-row) of the list |
| Template pack for django-crispy-forms | – |
| `list_filter_options` (filters above the list) | `list_filter_sheet = False` places them beside it |
| `display(formatting=...)` | Format the value in the method |
| `WysiwygWidget` | The widget of an editor package |
| Widgets for passwords with a button to show them, for Select2 and for JSON schemas | Django's `autocomplete_fields` are styled |
| Autocomplete fields for own forms (`UnfoldAdminAutocompleteModelChoiceField` and others) | – |
| Cached results and pages in the command search | – |
| The components `chart/cohort.html` and `layer.html` | – |
