"""Screenshots of the running example project, for pull requests.

    uv run python scripts/screenshot.py OUT_DIR home=/admin/ books=/admin/library/book/ [--dark] [--mobile]

`name=/path/ -> SELECTOR` clicks the selector first; `key:Control+k` and `type:text` use the keyboard. The
files are named after the variant.
"""

import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://localhost:8000"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("pages", nargs="+", metavar="name=/path/[ -> selector to click]")
    parser.add_argument("--dark", action="store_true")
    parser.add_argument("--mobile", action="store_true")
    parser.add_argument("--anonymous", action="store_true")
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--language", default="en")
    parser.add_argument("--height", type=int, default=800)
    parser.add_argument("--base", default=BASE)
    options = parser.parse_args()
    options.out.mkdir(parents=True, exist_ok=True)
    suffix = "".join(
        f"-{name}"
        for name, given in (
            (options.language, options.language != "en"),
            ("dark", options.dark),
            ("mobile", options.mobile),
        )
        if given
    )

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(
            color_scheme="dark" if options.dark else "light",
            viewport={"width": 390 if options.mobile else 1280, "height": options.height},
            device_scale_factor=2 if options.mobile else 1,
            locale=options.language,
            reduced_motion="reduce",
        )
        page = context.new_page()
        problems: list[str] = []
        page.on("console", lambda message: message.type == "error" and problems.append(message.text))
        page.on("pageerror", lambda error: problems.append(str(error)))
        if not options.anonymous:
            page.goto(f"{options.base}/admin/login/?next=/admin/")
            page.fill("[name=username]", "admin")
            page.fill("[name=password]", "admin")
            page.click("#login-form [type=submit]")
        for entry in options.pages:
            name, _, rest = entry.partition("=")
            path, *clicks = [part.strip() for part in rest.split("->")]
            page.goto(options.base + path)
            for selector in clicks:
                if selector.startswith("key:"):
                    page.keyboard.press(selector[4:])
                elif selector.startswith("type:"):
                    page.keyboard.type(selector[5:])
                else:
                    page.click(selector)
                page.wait_for_timeout(350)
            file = options.out / f"{name}{suffix}.png"
            page.wait_for_timeout(100)
            page.screenshot(path=file, full_page=options.full)
            print(file)
        browser.close()
    for problem in dict.fromkeys(problems):
        print("CONSOLE:", problem)


if __name__ == "__main__":
    main()
