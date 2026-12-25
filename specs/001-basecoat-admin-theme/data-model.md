# Data Model: Basecoat theme for the Django admin

The library has no database models. These are the immutable values of the domain layer.

| Value | Fields | Rules |
|---|---|---|
| `Location` | `path`, `query` | A link matches when its path equals the location or is a parent of it at a `/` boundary; the index only matches exactly |
| `NavItem` | `title`, `link`, `icon`, `badge`, `badge_variant`, `active`, `items` | Of all matching items only the longest path is current; an explicit `active` wins |
| `NavGroup` | `title`, `items`, `collapsible`, `separator`, `badge` | A group without visible items is dropped |
| `Tab` / `TabGroup` | `title`, `link`, `active` / `items`, `models` | Query parameters in the link must match for a tab to be current |
| `Theme` | `light`, `dark` (token to colour), `radius` | Token names and colour values are validated; anything else is a configuration error |
| `ActionSpec` | `name`, `title`, `path`, `icon`, `variant`, `has_dialog`, `attrs` | |
| `ActionMenu` | `title`, `icon`, `variant`, `items` | Dropped when no item is permitted |
| `SearchResult` | `title`, `description`, `link`, `icon` | |
