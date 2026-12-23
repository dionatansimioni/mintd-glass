#!/usr/bin/env python3
"""Testa o tema gerado: contraste, marcadores não resolvidos e sintaxe GTK3."""
import json, pathlib, re, subprocess, sys, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
PALETTE = json.loads((ROOT / "theme/palette.json").read_text())


def rgba(c):
    if c.startswith("#"):
        return [int(c[i:i + 2], 16) for i in (1, 3, 5)] + [1.0]
    return [float(x) for x in re.findall(r"[\d.]+", c)]


def over(top, under):
    a = top[3]
    return [top[i] * a + under[i] * (1 - a) for i in range(3)] + [1.0]


def contrast(a, b):
    def lum(c):
        v = [x / 255 for x in c[:3]]
        v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


class Theme(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        subprocess.run([sys.executable, ROOT / "tools/build-theme.py", cls.tmp.name], check=True, stdout=subprocess.DEVNULL)
        cls.themes = [pathlib.Path(cls.tmp.name) / "themes" / p["name"] for p in PALETTE.values()]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_contrast(self):
        """Texto legível (WCAG 4.5) no vidro, até sobre wallpaper branco ou preto."""
        for mode, p in PALETTE.items():
            self.assertGreaterEqual(contrast(rgba(p["on_accent"]), rgba(p["accent"])), 4.5, f"{mode} destaque")
            for wall in ([255, 255, 255, 1.0], [0, 0, 0, 1.0]):
                glass = over(rgba(p["glass"]), wall)
                for fg in ("fg", "fg_dim"):
                    with self.subTest(mode=mode, fg=fg, wall=wall[0]):
                        self.assertGreaterEqual(round(contrast(rgba(p[fg]), glass), 2), 4.5 if fg == "fg" else 3.0)

    def test_tooltip_and_indicator(self):
        for mode, p in PALETTE.items():
            for wall in ([255, 255, 255, 1.0], [0, 0, 0, 1.0], [0, 120, 255, 1.0]):
                self.assertGreaterEqual(contrast(rgba(p["fg"]), over(rgba(p["tooltip"]), wall)), 4.5, f"{mode} dica")
                self.assertGreaterEqual(contrast(rgba(p["mark"]), over(rgba(p["glass"]), wall)), 3, f"{mode} indicador")

    def test_no_black_lines(self):
        """Nenhuma borda quase preta nem contorno de 1px do Mint-Y no tema escuro."""
        tmp = self.tmp.name
        css = (pathlib.Path(tmp) / "themes/MintD-Glass-Dark/gtk-3.0/gtk.css").read_text()
        self.assertNotRegex(css, r"(?i)#(202023|18181b|050506)")
        for png in pathlib.Path(tmp).glob("themes/*/gtk-3.0/assets/*.png"):
            from PIL import Image
            Image.open(png).load()    # a recoloração não pode corromper a imagem

    def test_terminal_palette(self):
        """O próprio Velocitty precisa aceitar a paleta, com texto legível."""
        for mode, colors in PALETTE.items():
            glass = over(rgba(colors["glass"]), [128, 128, 128, 1])
            self.assertEqual(len(colors["terminal"]), 16)
            for i, c in enumerate(colors["terminal"]):
                if i not in (0, 7, 8, 15):    # pretos e brancos servem de fundo
                    self.assertGreaterEqual(contrast(rgba(c), glass), 3, f"{mode} cor {i + 1}")
        sys.path.append("/usr/lib/python3/dist-packages")
        try:
            from velocitty import palette
        except (ImportError, ValueError):
            self.skipTest("velocitty ausente")
        tmp = self.tmp.name
        for variant in palette._read(f"{tmp}/MintD-Glass.palette").values():
            palette.build_css(variant)
            self.assertEqual(len(palette.terminal_colors(variant)), 16)

    def test_icons_keep_their_theme_at_any_size(self):
        """No Nemo, mudar o zoom não pode trocar o desenho de pastas e arquivos."""
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
        tmp = self.tmp.name
        theme = Gtk.IconTheme()
        # Uma cópia antiga do tema no sistema não pode trazer o Adwaita de volta.
        extra = tempfile.TemporaryDirectory()
        self.addCleanup(extra.cleanup)
        old = pathlib.Path(extra.name, "MintD-Glass")
        old.mkdir()
        (old / "Adwaita").symlink_to("/usr/share/icons/Adwaita")
        theme.set_search_path([f"{tmp}/icons", extra.name, "/usr/share/icons"])
        theme.set_custom_theme("MintD-Glass")
        base = pathlib.Path("/usr/share/icons")
        for folder in ("Mint-Y-Blue/places/48", "Mint-Y/mimetypes/48"):
            wrong = set()
            for name in {f.stem for f in (base / folder).glob("*.png")}:
                for scale in (1, 2):
                    for size in (*range(8, 130, 3), 16, 24, 32, 48, 64, 96, 128, 144, 192, 256, 512):
                        path = theme.lookup_icon_for_scale(name, size, scale, 0).get_filename()
                        if "/Mint-Y" not in path:
                            wrong.add((name, path))
            self.assertEqual(wrong, set(), folder)

    def test_small_folders_and_switches(self):
        from PIL import Image, ImageChops
        tmp = self.tmp.name
        places = pathlib.Path(tmp, "icons/MintD-Glass/Mint-Y-Blue/places")
        for name in ("folder", "folder-documents", "user-home"):
            big, two = (Image.open(places / d / f"{name}.png").convert("RGBA") for d in ("32", "16@2x"))
            self.assertIsNone(ImageChops.difference(big, two).getbbox(), name)
            self.assertEqual(Image.open(places / "16" / f"{name}.png").size, (16, 16))
        for theme in ("MintD-Glass", "MintD-Glass-Dark"):
            css = pathlib.Path(tmp, "themes", theme, "gtk-3.0/gtk.css")
            files = set(re.findall(r'url\("(assets/mintd-[^"]+)"\)', css.read_text()))
            self.assertEqual(len(files), 10)
            for f in files:
                self.assertTrue((css.parent / f).exists(), f)
        for colors in PALETTE.values():    # o Nemo pinta de branco o que não for opaco
            self.assertRegex(colors["trough"], r"^#[0-9a-f]{6}$")

    def test_placeholders_and_accent(self):
        for t in self.themes:
            for f in t.rglob("*.css"):
                text = f.read_text()
                self.assertNotIn("{{", text, f)
                bare = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
                self.assertEqual(bare.count("{"), bare.count("}"), f"chaves desbalanceadas em {f}")
                self.assertNotIn("#0c75de", text.lower(), f)

    def test_icons(self):
        """Apps mostram a própria marca; pastas e símbolos vêm do Mint."""
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
        theme = Gtk.IconTheme()
        theme.prepend_search_path(str(pathlib.Path(self.tmp.name) / "icons"))
        theme.set_custom_theme("MintD-Glass")
        find = lambda n: theme.lookup_icon(n, 48, 0).get_filename()
        for n in ("firefox", "libreoffice-writer"):
            if pathlib.Path(f"/usr/share/icons/hicolor/48x48/apps/{n}.png").exists():
                self.assertIn("/hicolor/", find(n))
        for n in ("org.gnome.Calculator", "mintinstall", "cs-themes"):
            self.assertIn("icons/MintD-Glass/apps", find(n))
        for n in ("folder", "user-trash", "folder-download"):
            self.assertIn("Mint-Y-Blue/places", find(n))

    def test_gtk3_parses(self):
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk
        files = [t / "gtk-3.0/gtk.css" for t in self.themes] + [ROOT / "theme/user-gtk-3.0.css"]
        for f in files:
            errors = []
            prov = Gtk.CssProvider()
            prov.connect("parsing-error", lambda p, s, e: errors.append(f"{s.get_start_line() + 1}: {e.message}"))
            try:
                prov.load_from_path(str(f))
            except Exception as e:
                errors.append(str(e))
            self.assertEqual([e for e in errors if "deprecated" not in e.lower()], [], f)

    def test_nemo_sidebar_selection_is_glass(self):
        """A lateral do Nemo não pode usar o azul do Mint-Y, que é o dos arquivos selecionados."""
        script = """
import sys, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
Gtk.init([])
css = Gtk.CssProvider(); css.load_from_path(sys.argv[1])
def box(cls, child):
    b = Gtk.Box(); b.add(child); b.get_style_context().add_class(cls); return b
for cls in ("places-treeview", "arquivos"):
    tree = Gtk.TreeView(); tree.get_style_context().add_class(cls)
    tree.get_style_context().add_class("cell")    # como o GTK desenha cada linha
    window = Gtk.OffscreenWindow(); window.get_style_context().add_class("nemo-window")
    window.add(box("sidebar" if cls == "places-treeview" else "nemo-window-pane", tree))
    context = tree.get_style_context()
    Gtk.StyleContext.add_provider_for_screen(window.get_screen(), css, 900)
    context.set_state(Gtk.StateFlags.SELECTED | Gtk.StateFlags.FOCUSED)
    print(round(context.get_background_color(context.get_state()).alpha, 2))
"""
        for theme, alpha in (("MintD-Glass", "0.16"), ("MintD-Glass-Dark", "0.2")):
            css = pathlib.Path(self.tmp.name, "themes", theme, "gtk-3.0/gtk.css")
            out = subprocess.run([sys.executable, "-W", "ignore", "-c", script, css], capture_output=True, text=True)
            self.assertEqual(out.stdout.split(), [alpha, "1.0"], out.stderr[-600:])


if __name__ == "__main__":
    unittest.main()
