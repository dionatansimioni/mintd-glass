#!/usr/bin/env python3
"""Testa o que vai a público: site, READMEs e pacotes do Cinnamon Spices."""
import html.parser, json, pathlib, re, subprocess, sys, tempfile, unittest

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGES = [ROOT / p for p in ("README.md", "README.pt-BR.md", "CONTRIBUTING.md", "docs/spices.md", "docs/index.html")]


class Pages(unittest.TestCase):
    def test_local_links_exist(self):
        for page in PAGES:
            links = re.findall(r'\]\(([^)\s]+)\)|(?:src|href)="([^"]+)"', page.read_text())
            for link in filter(None, (a or b for a, b in links)):
                if not re.match(r"https?:|#", link):
                    self.assertTrue((page.parent / link).exists(), f"{page.name}: {link}")

    def test_site_has_both_languages(self):
        found = {"pt": 0, "en": 0}

        class Parser(html.parser.HTMLParser):
            def handle_starttag(self, tag, attrs):
                lang = dict(attrs).get("lang")
                if lang in found and tag != "html":
                    found[lang] += 1
        Parser().feed((ROOT / "docs/index.html").read_text())
        self.assertGreater(found["pt"], 30)
        self.assertEqual(found["pt"], found["en"])

    def test_before_and_after_have_the_same_size(self):
        images = sorted((ROOT / "docs/img").glob("*-before*.webp"))
        self.assertEqual(len(images), 9)
        for before in images:
            after = before.with_name(before.name.replace("-before", "-after"))
            self.assertEqual(Image.open(before).size, Image.open(after).size, before.name)


class Spices(unittest.TestCase):
    """As regras do Spices que o validador oficial não confere, e as principais que ele confere."""

    def test_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, ROOT / "tools/build-spices.py", tmp, "autor"], check=True)
            packages = [p for kind in pathlib.Path(tmp).iterdir() for p in kind.iterdir()]
            self.assertEqual(len(packages), 4)
            for package in packages:
                files = package / "files" / package.name
                self.assertEqual([p.name for p in (package / "files").iterdir()], [package.name])
                self.assertEqual(json.loads((package / "info.json").read_text())["author"], "autor")
                self.assertNotRegex((package / "README.md").read_text(), r"https?://|github|install\.sh")
                kinds = {p.suffix for p in package.rglob("*") if p.is_file()}
                self.assertLessEqual(kinds, {".css", ".js", ".json", ".md", ".png", ".po", ".pot", ".svg", ".theme"})
                self.assertEqual([p for p in package.rglob("*") if p.is_symlink()], [])
                if (files / "metadata.json").exists():
                    text = (files / "metadata.json").read_text()
                    self.assertTrue(text.isascii())
                    self.assertEqual(json.loads(text)["uuid"], package.name)
                    self.assertFalse({"icon", "dangerous", "last-edited"} & set(json.loads(text)))
                    icon = Image.open(files / "icon.png")
                    self.assertEqual(icon.width, icon.height)


if __name__ == "__main__":
    unittest.main()
