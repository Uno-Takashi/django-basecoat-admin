"""The example project as static pages, to look at the theme without a server.

    uv run python scripts/build_preview.py build/preview [--languages en ja] [--objects 3]

Open `index.html` of the folder in a browser. It leads to the pages in your language. The pages are real
answers of the admin. What needs a server, such as saving or running an action, says so.
`preview/preview.js` answers the command search and the dialogs from what was stored here.
"""

import argparse
import hashlib
import json
import multiprocessing
import os
import posixpath
import re
import shutil
import sys
from collections import Counter, deque
from html import escape, unescape
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

HERE = Path(__file__).resolve().parent
START = "/admin/"
LOGIN = "/admin/login/"
SEARCH = "/admin/basecoat/search/"
# Pages of Django's admin that only show something, and the own page of the example.
PAGES = re.compile(r"index|app_list|password_change|.+_(changelist|add|change|history|delete|report)")
MISSING = "#static-preview"
ADDRESS = re.compile(r'(\s(?:href|src|action|formaction|data-scripts|data-url|data-href-template)=")([^"]*)"')
INDEX = """<!DOCTYPE html>
<html lang="en">
<meta charset="utf-8">
<title>Preview</title>
<script>
  const languages = LANGUAGES;
  const chinese = (tag) => (/hant|tw|hk|mo/.test(tag) ? 'zh-hant' : 'zh-hans');
  const known = (tag) => {
    const wanted = tag.startsWith('zh') ? chinese(tag) : tag;
    return languages.find((code) => code === wanted) ??
      languages.find((code) => code.split('-')[0] === wanted.split('-')[0]);
  };
  const found = navigator.languages.map((tag) => known(tag.toLowerCase())).find(Boolean) ?? languages[0];
  location.replace(`${found}/START`);
</script>
<noscript><meta http-equiv="refresh" content="0; url=FIRST/START"></noscript>
<a href="FIRST/START">Preview</a>
"""
DIALOG = re.compile(r'<a href="([^"]+)" data-action-dialog')


def split(address: str) -> tuple[str, str]:
    parts = urlsplit(address)
    return parts.path, parts.query


def file_of(address: str) -> str:
    """`/admin/shop/order/?o=1` is `admin/shop/order/index-3f2a81c0.html`."""
    path, query = split(address)
    name = unquote(path).strip("/")
    if Path(name).suffix:
        return name
    suffix = f"-{hashlib.sha256(query.encode()).hexdigest()[:8]}" if query else ""
    return posixpath.join(name, f"index{suffix}.html")


class Builder:
    def __init__(self, out: Path, languages: list[str], objects: int) -> None:
        self.out = out
        self.languages = languages
        self.objects = objects

    def build(self) -> int:
        from django.contrib.auth import get_user_model
        from django.core.management import call_command
        from django.test import Client

        call_command("demo", verbosity=0, stdout=open(os.devnull, "w"))  # noqa: SIM115
        call_command("collectstatic", interactive=False, verbosity=0)
        shutil.copytree(HERE / "preview", self.out / "static/preview")
        self.user = Client()
        self.user.force_login(get_user_model().objects.get(username="admin"))
        self.visitor = Client()
        index = INDEX.replace("LANGUAGES", json.dumps(self.languages))
        index = index.replace("FIRST", self.languages[0]).replace("START", file_of(START))
        (self.out / "index.html").write_text(index, encoding="utf-8")
        # Every process gets its own copy of the database, which is in the memory.
        with multiprocessing.get_context("fork").Pool(min(len(self.languages), os.cpu_count() or 1)) as pool:
            return sum(pool.map(self.build_language, self.languages, chunksize=1))

    def build_language(self, language: str) -> int:
        self.language = language
        self.pages: dict[str, str] = {}
        self.dialogs: dict[str, str] = {}
        self.assets: dict[str, str] = {}
        self.crawl()
        login = self.get(self.visitor, LOGIN)
        self.pages[LOGIN] = login.content.decode().replace(" required", "")  # Nobody has a password here.
        for address, html in self.pages.items():
            self.write(file_of(address), self.rewrite(address, html))
        for address, text in self.assets.items():
            self.write(file_of(split(address)[0]), text)
        answers = {
            "dialogs": {file_of(a): self.rewrite(None, html) for a, html in self.dialogs.items()},
            "search": self.rewrite(None, self.search_results()),
            "languages": self.languages,
        }
        self.write("answers.js", f"window.PREVIEW = {json.dumps(answers, ensure_ascii=False)};\n")
        return len(self.pages)

    # Collecting

    def get(self, client, address: str, **headers: str):
        return client.get(address, headers={"accept-language": self.language, **headers})

    def crawl(self) -> None:
        """Every page that can be reached, but only the first objects of each list."""
        seen: Counter[tuple[str, str]] = Counter()
        waiting = deque([START])
        known = {START}
        while waiting:
            address = waiting.popleft()
            response = self.get(self.user, address)
            if response.status_code != 200 or not response["Content-Type"].startswith("text/html"):
                continue
            html = self.pages[address] = response.content.decode()
            for link in re.findall(r'<a [^>]*?href="([^"#]*)"', html):
                target = urljoin(address, unescape(link))
                if target in known or not self.is_wanted(target, address, seen):
                    continue
                known.add(target)
                waiting.append(target)
            for link in DIALOG.findall(html):
                target = urljoin(address, unescape(link))
                if target not in self.dialogs and "?" not in address:
                    answer = self.get(self.user, target, **{"x-basecoat-dialog": "form"})
                    self.dialogs[target] = answer.content.decode()

    def is_wanted(self, address: str, source: str, seen: Counter[tuple[str, str]]) -> bool:
        from django.urls import Resolver404, resolve

        path, query = split(address)
        if not address.startswith(START):
            return False
        try:
            match = resolve(path)
        except Resolver404:
            return False
        name = match.url_name or ""
        if not PAGES.fullmatch(name):
            return False
        if query:  # Sorted, filtered and further pages of a list, but no combinations of them
            return source == path and "_popup" not in query
        if "object_id" in match.kwargs:
            if "?" in source:
                return False
            seen[source, name] += 1
            return seen[source, name] <= self.objects
        return True

    def search_results(self) -> str:
        """All results that a single letter finds. The script searches in them."""
        found: dict[str, None] = {}
        for letter in "abcdefghijklmnopqrstuvwxyz0123456789":
            html = self.get(self.user, f"{SEARCH}?s={letter}").content.decode()
            found |= dict.fromkeys(re.findall(r'<a role="option".*?</a>', html, re.DOTALL))
        return "".join(option for option in found if self.is_stored(option))

    def is_stored(self, option: str) -> bool:
        return unescape(re.search(r'href="([^"]*)"', option)[1]) in self.pages

    # Writing

    def rewrite(self, address: str | None, html: str) -> str:
        """Relative addresses of files. `None` is for pieces, which the script resolves from the folder."""
        source = file_of(address) if address else "index.html"

        def relative(target: str) -> str:
            return posixpath.relpath(target, posixpath.dirname(source) or ".")

        def resolve_one(value: str) -> str:
            if value.startswith("#"):
                return value
            target = urljoin(address or START, value)
            path, _ = split(target)
            if urlsplit(target).scheme:
                return target
            if path.startswith("/static/"):
                return relative(posixpath.join("..", path.strip("/")))
            if path.endswith(("theme.css", "jsi18n/")):
                self.assets.setdefault(self.asset(path), self.get(self.user, target).content.decode())
                return relative(file_of(self.asset(path)))
            if target.split("#")[0] in self.pages:
                return relative(file_of(target.split("#")[0]))
            return relative(file_of(target)) if target in self.dialogs else MISSING

        def replace(match: re.Match) -> str:
            name, value = match[1], unescape(match[2])
            if name.strip().startswith("data-scripts"):
                value = " ".join(resolve_one(part) for part in value.split())
            elif name.strip().startswith("data-url"):
                value = "#search"
            elif name.strip().startswith(("action", "formaction")):
                # Signing in and out are links between pages. Everything else is stopped by the script.
                path = split(urljoin(address or START, value))[0]
                following = {"/admin/logout/": LOGIN, LOGIN: START}.get(path)
                value = relative(file_of(following)) if following else MISSING
            else:
                value = resolve_one(value)
            return f'{name}{escape(value)}"'

        html = ADDRESS.sub(replace, html)
        html = re.sub(r' nonce="[^"]*"', "", html)
        html = re.sub(r'(name="csrfmiddlewaretoken" value=")[^"]*', r"\1", html)
        folder = relative("../static/preview")
        head = (
            f'<link rel="stylesheet" href="{folder}/preview.css">\n'
            f'<script src="{relative("answers.js")}"></script>\n'
            f'<script src="{folder}/preview.js"></script>\n</head>'
        )
        return html.replace("</head>", head, 1)

    @staticmethod
    def asset(path: str) -> str:
        return path if path.endswith(".css") else f"{path.rstrip('/')}.js"

    def write(self, name: str, text: str) -> None:
        file = self.out / self.language / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("out", type=Path)
    parser.add_argument("--languages", nargs="+", help="otherwise all of the example project")
    parser.add_argument(
        "--objects", type=int, default=3, help="how many objects of each list get their pages"
    )
    options = parser.parse_args()
    out = options.out.resolve()
    if out.exists() and any(out.iterdir()) and not (out / "static/preview").is_dir():
        parser.error(f"{out} is not empty, and not an earlier preview.")
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)

    sys.path.insert(0, str(HERE.parent / "tests"))
    os.environ["DJANGO_SETTINGS_MODULE"] = "example.demo_settings"
    import django
    from django.conf import settings

    settings.DATABASES["default"]["NAME"] = ":memory:"
    settings.STATIC_ROOT = out / "static"
    django.setup()
    languages = options.languages or [code for code, _name in settings.LANGUAGES]
    count = Builder(out, languages, options.objects).build()
    print(f"{count} pages in {out}")


if __name__ == "__main__":
    main()
