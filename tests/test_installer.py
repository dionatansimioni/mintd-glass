#!/usr/bin/env python3
"""Testa instalar, alternar e desinstalar em um perfil descartável."""
import os, pathlib, shutil, subprocess, sys, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class Installer(unittest.TestCase):
    def run_steps(self, script):
        """Roda `script` (bash) em HOME e D-Bus próprios e devolve a saída."""
        with tempfile.TemporaryDirectory() as home:
            run = pathlib.Path(home, "run"); run.mkdir(mode=0o700)
            env = dict(os.environ, HOME=home, XDG_CONFIG_HOME=f"{home}/config", XDG_DATA_HOME=f"{home}/data",
                       XDG_CACHE_HOME=f"{home}/cache", XDG_RUNTIME_DIR=str(run), PY=sys.executable, ROOT=str(ROOT))
            env.pop("DBUS_SESSION_BUS_ADDRESS", None)
            r = subprocess.run(["dbus-run-session", "--", "bash", "-euc", script], env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr[-1500:])
            return r.stdout

    DUMP = 'dump(){ for s in org.cinnamon org.cinnamon.theme org.cinnamon.desktop.interface org.cinnamon.desktop.background org.cinnamon.desktop.wm.preferences org.x.apps.portal org.nemo.desktop $(gsettings list-schemas | grep -x org.x.velocitty); do gsettings list-recursively $s; done; }\n'

    def test_uninstall_restores_everything(self):
        """Inclusive após instalar duas vezes, e sem tocar no CSS do usuário."""
        out = self.run_steps(self.DUMP + '''
            mkdir -p "$XDG_CONFIG_HOME/gtk-3.0"; echo "/* do usuario */" > "$XDG_CONFIG_HOME/gtk-3.0/gtk.css"
            gsettings set org.cinnamon.theme name Mint-Y-Dark-Aqua
            mkdir -p "$XDG_DATA_HOME/flatpak/overrides"; printf '[Context]\nfilesystems=xdg-music;\n' > "$XDG_DATA_HOME/flatpak/overrides/global"
            dump > $HOME/before
            $PY $ROOT/installer.py install dark; $PY $ROOT/installer.py install light
            grep -c 'xdg-music;~/.themes:ro' "$XDG_DATA_HOME/flatpak/overrides/global" | sed s/^/flatpak=/
            dump > $HOME/during; ! cmp -s $HOME/before $HOME/during
            $PY "$XDG_DATA_HOME/diolinux-theme/installer.py" uninstall
            dump > $HOME/after; diff $HOME/before $HOME/after
            echo "css=$(cat "$XDG_CONFIG_HOME/gtk-3.0/gtk.css")"
            echo "override=$(grep filesystems "$XDG_DATA_HOME/flatpak/overrides/global")"
            echo "gtk4=$(ls "$XDG_CONFIG_HOME/gtk-4.0" | wc -l)"
            echo "sobras=$(find "$XDG_DATA_HOME" "$HOME/.themes" -iname '*diolinux*' | wc -l)"''')
        self.assertIn("css=/* do usuario */\n", out)
        self.assertIn("sobras=0", out)
        self.assertIn("gtk4=0", out)
        self.assertIn("override=filesystems=xdg-music;\n", out)
        if shutil.which("flatpak"):
            self.assertIn("flatpak=1", out)

    def test_layout_and_mode(self):
        out = self.run_steps('''
            $PY $ROOT/installer.py install dark; $PY $ROOT/installer.py mode light
            gsettings get org.cinnamon.theme name; gsettings get org.x.apps.portal color-scheme
            gsettings get org.cinnamon enabled-applets''')
        self.assertIn("'Diolinux'", out)
        self.assertIn("prefer-light", out)
        self.assertIn("panel1:left:0:diolinux-menu@diolinux.com.br", out)
        self.assertIn("panel1:center:0:grouped-window-list@cinnamon.org", out)
        self.assertNotIn(":menu@cinnamon.org", out)


    def test_update_backs_up_new_keys_only(self):
        """Quem vem de uma versão anterior também precisa poder voltar atrás."""
        out = self.run_steps('''
            gsettings set org.nemo.desktop font "Original 11"
            $PY $ROOT/installer.py install dark
            b="$XDG_DATA_HOME/diolinux-theme/backup.json"
            $PY - "$b" <<'P'
import json, sys
d = json.load(open(sys.argv[1])); d.pop("org.nemo.desktop font"); d["org.cinnamon.theme name"] = "'Guardado'"; json.dump(d, open(sys.argv[1], "w"))
P
            gsettings set org.nemo.desktop font "Outra 12"
            $PY $ROOT/installer.py install light; cat "$b"''')
        self.assertIn("'Outra 12'", out)
        self.assertIn("'Guardado'", out)


class Translations(unittest.TestCase):
    def test_every_setting_is_translated(self):
        import gettext, io, json
        sys.path.insert(0, str(ROOT))
        import installer
        for po, mo in installer.locale_files():
            tr = gettext.GNUTranslations(io.BytesIO(installer.compile_po(po.read_text())))
            schema = json.loads((po.parent.parent / "settings-schema.json").read_text())
            texts = [v["description"] for v in schema.values() if "description" in v] + [o for v in schema.values() for o in v.get("options", {})]
            self.assertTrue(texts)
            for text in texts:
                self.assertNotEqual(tr.gettext(text), text, f"{mo.name}: {text}")


class System(unittest.TestCase):
    def test_copy_and_remove(self):
        sys.path.insert(0, str(ROOT))
        import installer
        with tempfile.TemporaryDirectory() as tmp:
            installer.SYSTEM, installer.COLORS_DIR = pathlib.Path(tmp, "share"), pathlib.Path(tmp, "ausente")
            installer.SYSTEM.mkdir()
            installer.system_files()
            for path in ("themes/Diolinux/gtk-3.0/gtk.css", "themes/Diolinux-Dark/gtk-3.0/gtk.css", "icons/Diolinux/index.theme", "fonts/diolinux"):
                self.assertTrue((installer.SYSTEM / path).exists(), path)
            installer.system_files(remove=True)
            self.assertEqual([p for p in installer.SYSTEM.rglob("*iolinux*")], [])
        installer.COLORS_DIR = pathlib.Path("/usr/share/folder-color-switcher/colors.d")


class FolderColors(unittest.TestCase):
    def test_swatches_follow_the_menu_order(self):
        sys.path.insert(0, str(ROOT))
        import installer
        icons = installer.color_list()
        if not icons:
            self.skipTest("folder-color-switcher ausente")
        css = installer.swatch_css()
        for n, icon in enumerate(icons, 2):
            self.assertIn(f":nth-child({n}) {{ background-image: linear-gradient(to bottom, {icon['color']},", css)
        self.assertEqual([i["theme"] for i in icons].count("Diolinux"), 1)


if __name__ == "__main__":
    unittest.main()
