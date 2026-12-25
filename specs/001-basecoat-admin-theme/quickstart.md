# Quickstart: Basecoat theme for the Django admin

## Develop

```bash
devcontainer up --workspace-folder .
devcontainer exec --workspace-folder . uv run pytest          # parallel by default (-n auto)
devcontainer exec --workspace-folder . uv run nox             # every supported Django and Python
devcontainer exec --workspace-folder . npm --prefix frontend run build   # after changing CSS or templates
```

## See it

```bash
uv run python tests/example/manage.py demo
uv run python tests/example/manage.py runserver
```

Run them in VS Code inside the container, which forwards the port, or outside of it. Open http://localhost:8000/admin/ and
sign in as `admin` with the password `admin`.

## Validate the stories

| Story | Check |
|---|---|
| US1 | Open Users (a plain admin class): list, form and delete pages are themed |
| US2 | `uv run nox` passes; on 6.1 a book's change form offers "Archive" |
| US3 | The sidebar shows groups, icons and a badge; a user without permission sees fewer items |
| US4 | Orders: buttons above the list, on rows, on the form, next to Save, and some with a dialog |
| US5 | Products: open Filters, apply a price range. Orders: a date range |
| US6 | An order: tabs, inlines, a field that appears with the status "Sent", a warning when leaving |
| US7 | Press Ctrl+K and type "order" |
| US8 | The index shows cards and a chart |
