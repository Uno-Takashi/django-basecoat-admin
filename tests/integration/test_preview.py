"""The static pages of `scripts/build_preview.py`. The browser tests open them."""

import re
import subprocess
import sys
from pathlib import Path

ADDRESS = re.compile(r'\s(?:href|src|action|formaction)="([^"]*)"')


def test_pages(preview):
    for language, title in [("en", "Site administration"), ("ja", "サイト管理"), ("ar", "إدارة الموقع")]:
        html = (preview / language / "admin/index.html").read_text(encoding="utf-8")
        assert f'<html lang="{language}"' in html
        assert f"<h1>{title}</h1>" in html
    assert 'dir="rtl"' in html
    assert "url=en/admin/index.html" in (preview / "index.html").read_text(encoding="utf-8")

    pages = list(preview.rglob("*.html"))
    assert {file.parent.name for file in pages} >= {"admin", "order", "book", "change", "delete", "login"}
    broken = set()
    for page in pages:
        html = page.read_text(encoding="utf-8")
        assert "nonce=" not in html
        assert 'src="/' not in html
        # A dialog has no page of its own.
        for address in ADDRESS.findall(re.sub(r'<a href="[^"]*" data-action-dialog', "", html)):
            if address and not re.match(r"#|https?:", address):
                file = page.parent / address.split("#")[0]
                if not file.is_file():
                    broken.add((str(page.relative_to(preview)), address))
    assert broken == set()  # Every address leads to a file.


def test_the_preview_does_not_replace_other_files(tmp_path):
    (tmp_path / "work.txt").write_text("mine", encoding="utf-8")
    script = Path(__file__).parents[2] / "scripts/build_preview.py"
    result = subprocess.run([sys.executable, script, tmp_path], capture_output=True, text=True, check=False)
    assert result.returncode == 2
    assert "is not empty" in result.stderr
    assert (tmp_path / "work.txt").read_text(encoding="utf-8") == "mine"
