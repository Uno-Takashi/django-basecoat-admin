# Settings

Everything is in one dictionary, `BASECOAT_ADMIN`. All keys are optional.

Almost every value may be a constant, a function that gets the request, or the dotted path of such a function. A text
that is not the path of something importable is used as it is, and so is every text that a function returns.

```python
from django.templatetags.static import static
from django.urls import reverse_lazy

BASECOAT_ADMIN = {
    "SITE_HEADER": "Bookshop",
    "SITE_LOGO": lambda request: static("shop/logo.svg"),
    "ENVIRONMENT": "shop.admin_callbacks.environment",
    "SIDEBAR": {
        "navigation": [
            {
                "items": [
                    {
                        "title": "Orders",
                        "icon": "shopping-cart",
                        "link": reverse_lazy("admin:shop_order_changelist"),
                    }
                ]
            },
        ],
    },
}
```

Icons are named as on [lucide.dev](https://lucide.dev/icons). Common names of Material Symbols work too.

## Site

| Key | Default | Meaning |
|---|---|---|
| `SITE_TITLE` | Django's | End of the page title in the browser |
| `SITE_HEADER` | Django's | Name at the top of the sidebar |
| `SITE_SUBHEADER` | `None` | A second line below it |
| `SITE_VERSION` | `None` | Version of your project, shown in the sidebar |
| `SITE_SYMBOL` | `None` | Icon next to the name |
| `SITE_ICON` | `None` | Address of a picture instead of the symbol |
| `SITE_LOGO` | `None` | Address of a logo instead of symbol and name |
| `SITE_URL` | `"/"` | Where "View site" leads. `None` hides it |
| `SITE_DROPDOWN` | `None` | Links in a menu at the name of the site |
| `SITE_FAVICONS` | `[]` | Dictionaries with `href`, and optionally `rel`, `sizes`, `type` |
| `SITE_VIEWS` | `[]` | Own pages, see [Components](components.md#own-pages) |

`SITE_ICON` and `SITE_LOGO` may have one picture for each mode: `{"light": ..., "dark": ...}`.

Links (`SITE_DROPDOWN`, `ACCOUNT`) have `title`, `link`, `icon`, `permission` and `attrs` for more HTML attributes.

## Look

| Key | Default | Meaning |
|---|---|---|
| `STYLE` | `"vega"` | One of Basecoat's styles: `vega`, `nova`, `maia`, `lyra`, `mira`, `luma`, `sera`, `rhea` |
| `THEME` | `None` | `"light"` or `"dark"` fixes the mode. Otherwise the user chooses |
| `THEME_ACCENT` | `None` | Name of a Tailwind colour for buttons and links, such as `"indigo"` |
| `THEME_BASE` | `None` | Name of a Tailwind grey for everything else, such as `"slate"` |
| `COLORS` | `{}` | Own scales instead of names: `{"primary": {...}, "base": {...}}`, with the steps 50 to 950 |
| `TOKENS` | `{}` | Single Basecoat tokens for each mode |
| `BORDER_RADIUS` | the style's | A length such as `"0.5rem"` |
| `STYLES`, `SCRIPTS` | `[]` | Addresses of own stylesheets and scripts for every page |

Later rows win: first the scales from `THEME_ACCENT` and `THEME_BASE` or `COLORS`, then single tokens. The text colour on a
button is chosen so that its contrast is at least 4.5:1. This works for `#rrggbb`, `#rgb`, `rgb()`, `hsl()` and `oklch()`
without transparency. For other notations, such as `rebeccapurple`, set `primary-foreground` in `TOKENS`.

```python
BASECOAT_ADMIN = {
    "STYLE": "luma",
    "COLORS": {"primary": {"500": "#f97316", "600": "#c2410c"}},
    "TOKENS": {
        "light": {"sidebar": "oklch(0.98 0.01 80)"},
        "dark": {"sidebar": "oklch(0.2 0.01 80)"},
    },
}
```

## Pages

| Key | Default | Meaning |
|---|---|---|
| `SHOW_HISTORY` | `True` | The button "History" on forms |
| `SHOW_VIEW_ON_SITE` | `True` | The button "View on site" on forms |
| `SHOW_BACK_BUTTON` | `False` | A button that leads back to the list |
| `SHOW_LANGUAGES` | `False` | The language menu. Needs `django.conf.urls.i18n` in the addresses |
| `LANGUAGES` | | `navigation`: dictionaries with `code` and `name_local`, instead of Django's `LANGUAGES`. `action`: another address for the form |
| `LANGUAGE_FLAGS` | `{}` | Text before a language, by its code: `{"ja": "🇯🇵"}` |
| `ENVIRONMENT` | `None` | A label in the header: a text, or a text and a colour |
| `ENVIRONMENT_TITLE_PREFIX` | `None` | Text at the start of the page title |
| `ACCOUNT` | | `navigation`: links in the menu of the user |
| `GLOBAL_CALLBACK` | `None` | A function that returns more context for every page |
| `DASHBOARD_CALLBACK` | `None` | `function(request, context)` that returns the context of the first page |

```python
def environment(request):
    return "Production", "danger"
```

Colours of labels are `primary`, `secondary`, `success`, `info`, `warning`, `danger` and `outline`.

## Sidebar

| Key in `SIDEBAR` | Default | Meaning |
|---|---|---|
| `navigation` | `[]` | The groups. Without any, the sidebar lists all applications |
| `show_search` | `False` | A field that filters the sidebar |
| `show_all_applications` | `False` | All applications in a menu below the groups |

```python
"SIDEBAR": {
    "show_search": True,
    "navigation": [
        {
            "title": "Shop",
            "collapsible": True,
            "separator": True,
            "items": [
                {
                    "title": "Orders",
                    "icon": "shopping-cart",
                    "link": reverse_lazy("admin:shop_order_changelist"),
                    "badge": "shop.admin_callbacks.new_orders",
                    "badge_variant": "info",
                    "permission": "shop.view_order",
                },
                {
                    "title": "Stock",
                    "icon": "library",
                    "items": [
                        {"title": "Products", "link": reverse_lazy("admin:shop_product_changelist")},
                    ],
                },
            ],
        },
    ],
},
```

- `badge` and `badge_variant` work for a group too.
- `permission` is the name of a permission or a function that gets the request. A group without visible items disappears.
- The current item is found from the address. `active` decides it yourself, with a value or a function.
- `target` is the attribute of the link, for example `"_blank"`.

`navigation`, and `items` in it, may also be functions.

A hidden item does not protect its page. Django's own permissions do that.

## Tabs above lists and forms

`TABS` connects models that belong together:

```python
"TABS": [
    {
        "models": ["shop.product", "shop.category"],
        "items": [
            {"title": "Products", "link": reverse_lazy("admin:shop_product_changelist")},
            {
                "title": "Categories",
                "link": reverse_lazy("admin:shop_category_changelist"),
                "permission": "shop.view_category",
            },
        ],
    },
],
```

The tabs are shown on the lists of the models. `{"name": "shop.product", "detail": True}` shows them on its forms instead. A
group with `"page": "report"` is shown on own pages by `{% tab_list "report" %}`.

## Command search

Ctrl+K or ⌘K opens it. It always finds the pages of the admin that the user may see.

| Key in `COMMAND` | Default | Meaning |
|---|---|---|
| `search_models` | `False` | Also search records: `True` for all models with `search_fields`, or a list such as `["shop.order"]` |
| `search_callback` | `None` | `function(request, term)` that returns own results |
| `show_history` | `False` | The last 8 results that the user opened, kept in the browser |

```python
from basecoat_admin.dataclasses import SearchResult


def search(request, term):
    if term.lower() in "website":
        return [SearchResult("Website", "Opens the shop", "/", "globe")]
    return []
```

A `SearchResult` has a `title`, a `description`, a `link` and an `icon`.

Records are only found in models that the user may view, through the queryset of their admin: at most 20 per model and 100
in all.

## Login

| Key in `LOGIN` | Default | Meaning |
|---|---|---|
| `image` | `None` | Address of a picture beside the form |
| `redirect_after` | `None` | Where to go when no page was asked for |
| `form` | `None` | Dotted path of a subclass of `basecoat_admin.forms.AuthenticationForm` |

## Unknown keys

`manage.py check` reports them. Only `FORMS` and `SHOW_UI_WARNINGS`, which other themes know, are accepted without an
effect.
