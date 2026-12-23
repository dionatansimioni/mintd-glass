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
            $PY "$XDG_DATA_HOME/mintd-glass/installer.py" uninstall
            dump > $HOME/after; diff $HOME/before $HOME/after
            echo "css=$(cat "$XDG_CONFIG_HOME/gtk-3.0/gtk.css")"
            echo "override=$(grep filesystems "$XDG_DATA_HOME/flatpak/overrides/global")"
            echo "gtk4=$(ls "$XDG_CONFIG_HOME/gtk-4.0" | wc -l)"
            echo "sobras=$(find "$XDG_DATA_HOME" "$HOME/.themes" -iname '*mintd*' | wc -l)"''')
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
        self.assertIn("'MintD-Glass'", out)
        self.assertIn("prefer-light", out)
        self.assertIn("panel1:left:0:mintd-menu@diolinux.com.br", out)
        self.assertIn("panel1:center:0:grouped-window-list@cinnamon.org", out)
        self.assertNotIn(":menu@cinnamon.org", out)


    def test_update_backs_up_new_keys_only(self):
        """Quem vem de uma versão anterior também precisa poder voltar atrás."""
        out = self.run_steps('''
            gsettings set org.nemo.desktop font "Original 11"
            $PY $ROOT/installer.py install dark
            b="$XDG_DATA_HOME/mintd-glass/backup.json"
            $PY - "$b" <<'P'
import json, sys
d = json.load(open(sys.argv[1])); d.pop("org.nemo.desktop font"); d["org.cinnamon.theme name"] = "'Guardado'"; json.dump(d, open(sys.argv[1], "w"))
P
            gsettings set org.nemo.desktop font "Outra 12"
            $PY $ROOT/installer.py install light; cat "$b"''')
        self.assertIn("'Outra 12'", out)
        self.assertIn("'Guardado'", out)

    def test_adopts_an_installation_with_the_old_name(self):
        """O projeto já se chamou Diolinux: nada dele pode sobrar ou se perder."""
        out = self.run_steps('''
            old="$XDG_DATA_HOME/diolinux-theme"; spices="$XDG_CONFIG_HOME/cinnamon/spices"
            mkdir -p "$old" "$HOME/.themes/Diolinux-Dark" "$XDG_DATA_HOME/icons/Diolinux" "$XDG_CONFIG_HOME/gtk-3.0"
            mkdir -p "$XDG_DATA_HOME/cinnamon/extensions/diolinux-glass@diolinux.com.br" "$spices/diolinux-menu@diolinux.com.br"
            echo '{"org.cinnamon.theme name": "'"'Original'"'", "org.cinnamon enabled-extensions": null}' > "$old/backup.json"
            echo opcoes > "$spices/diolinux-menu@diolinux.com.br/diolinux-menu@diolinux.com.br.json"
            printf 'do usuario\n/* >>> diolinux-theme */\nvelho\n/* <<< diolinux-theme */\n' > "$XDG_CONFIG_HOME/gtk-3.0/gtk.css"
            gsettings set org.cinnamon enabled-extensions "['outra@x', 'diolinux-glass@diolinux.com.br']"
            gsettings set org.cinnamon enabled-applets "['panel1:left:0:diolinux-menu@diolinux.com.br:7']"
            $PY $ROOT/installer.py install dark
            gsettings get org.cinnamon enabled-extensions; gsettings get org.cinnamon enabled-applets
            cat "$spices/mintd-menu@diolinux.com.br/mintd-menu@diolinux.com.br.json"
            echo "velho=$(grep -c velho "$XDG_CONFIG_HOME/gtk-3.0/gtk.css")"
            echo "antigos=$(find "$HOME" -iname '*diolinux*' -not -name '*@diolinux.com.br*' | wc -l)"
            echo "xlets=$(find "$HOME" -name 'diolinux-*' | wc -l)"
            $PY $ROOT/installer.py uninstall; gsettings get org.cinnamon.theme name; cat "$XDG_CONFIG_HOME/gtk-3.0/gtk.css"''')
        self.assertIn("['outra@x', 'mintd-glass@diolinux.com.br']", out)
        self.assertIn("panel1:left:0:mintd-menu@diolinux.com.br:7", out)
        for line in ("opcoes", "velho=0", "antigos=0", "xlets=0", "'Original'", "do usuario"):
            self.assertIn(line, out)


class Translations(unittest.TestCase):
    def test_every_setting_is_translated(self):
        import gettext, io, json
        sys.path.insert(0, str(ROOT))
        import installer
        translations = {dest: source for dest, source in installer.user_files().items() if dest.suffix == ".mo"}
        self.assertEqual({mo.stem for mo in translations}, {installer.UUID, installer.MENU})
        for mo, content in translations.items():
            tr = gettext.GNUTranslations(io.BytesIO(content))
            schema = json.loads(next(ROOT.glob(f"*/{mo.stem}/settings-schema.json")).read_text())
            texts = [v["description"] for v in schema.values() if "description" in v] + [o for v in schema.values() for o in v.get("options", {})]
            self.assertTrue(texts)
            for text in texts:
                self.assertNotEqual(tr.gettext(text), text, f"{mo.name}: {text}")


class System(unittest.TestCase):
    def test_copy_and_remove(self):
        sys.path.insert(0, str(ROOT))
        import installer
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            share, colors = pathlib.Path(tmp, "share"), pathlib.Path(tmp, "colors.d")
            share.mkdir(); colors.mkdir()
            (colors / "Mint-Y.json").write_text('{"styles": [{"name": "Mint-Y", "icon-themes": [{"theme": "Mint-Y-Blue", "color": "#00f"}]}]}')
            with mock.patch.multiple(installer, SYSTEM=share, COLORS_DIR=colors):
                self.assertEqual(installer.system_deployment().installed(), [])
                installer.install_system()
                for path in ("themes/MintD-Glass/gtk-3.0/gtk.css", "themes/MintD-Glass-Dark/gtk-3.0/gtk.css", "icons/MintD-Glass/index.theme", "fonts/mintd-glass"):
                    self.assertTrue((share / path).exists(), path)
                self.assertIn('"MintD-Glass"', (colors / "MintD-Glass.json").read_text())
                # Uma cópia de antes de haver registro também precisa ser reconhecida.
                (share / "mintd-glass/installed.json").unlink()
                self.assertEqual(len(installer.system_deployment().installed()), 5)
                (share / "themes/Diolinux").mkdir()    # cópia com o nome antigo
                installer.install_system(remove=True)
            self.assertEqual([p for p in pathlib.Path(tmp).rglob("*iolinux*")], [])
            self.assertTrue((colors / "Mint-Y.json").exists())


class Record(unittest.TestCase):
    """O registro do que foi instalado, em uma pasta de teste."""

    def setUp(self):
        sys.path.insert(0, str(ROOT))
        import installer
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root, self.outside = pathlib.Path(tmp.name, "root"), pathlib.Path(tmp.name, "fora")
        self.root.mkdir(); self.outside.mkdir()
        self.record = self.root / "installed.json"
        self.make = lambda known=(): installer.Deployment(self.record, [self.root], known)

    def left(self):
        return sorted(str(p.relative_to(self.root)) for p in self.root.rglob("*") if p != self.record and not p.is_dir())

    def test_update_removes_what_is_no_longer_used(self):
        self.make().deploy({self.root / "a/mintd-velho": b"1", self.root / "a/mintd-fica": b"1"})
        self.make().deploy({self.root / "a/mintd-fica": b"2", self.root / "b/mintd-novo": b"2"})
        self.assertEqual(self.left(), ["a/mintd-fica", "b/mintd-novo"])
        self.assertEqual((self.root / "a/mintd-fica").read_bytes(), b"2")
        self.make().remove()
        self.assertEqual(self.left(), [])

    def test_never_deletes_what_is_not_ours(self):
        import json
        mine = [self.root / "documento.txt", self.outside / "mintd-glass.txt", self.root / "MintD-Glass/../../fora/mintd-glass.txt"]
        for path in mine[:2]:
            path.write_text("do usuário")
        self.record.write_text(json.dumps([str(p) for p in mine]))
        self.make().remove()
        self.assertTrue(all(p.exists() for p in mine[:2]))

    def test_link_is_removed_but_not_followed(self):
        (self.outside / "arquivo").write_text("fora")
        (self.root / "mintd-glass").symlink_to(self.outside)
        self.make().deploy({self.root / "mintd-glass": b"novo"})
        self.assertTrue((self.outside / "arquivo").exists())
        self.assertEqual((self.root / "mintd-glass").read_bytes(), b"novo")

    def test_interrupted_install_can_still_be_removed(self):
        with self.assertRaises(FileNotFoundError):
            self.make().deploy({self.root / "mintd-1": b"1", self.root / "mintd-2": self.outside / "inexistente"})
        self.make().remove()
        self.assertEqual(self.left(), [])

    def test_damaged_record_falls_back_to_the_known_places(self):
        old = self.root / "mintd-antigo"
        old.write_text("1"); self.record.write_text("{quebrado")
        self.make([old]).remove()
        self.assertEqual(self.left(), [])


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
        self.assertEqual([i["theme"] for i in icons].count("MintD-Glass"), 1)


if __name__ == "__main__":
    unittest.main()
