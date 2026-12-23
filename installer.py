#!/usr/bin/env python3
"""Instala, alterna e remove o tema Diolinux. Só usa a pasta do usuário,
exceto por folder-colors, que é opcional.

    installer.py install [light|dark]   instala (ou atualiza) e ativa
    installer.py mode light|dark        alterna claro/escuro
    installer.py folder-colors          (root) mantém o menu de cores de pastas
    installer.py uninstall              remove tudo e restaura as preferências

Antes da primeira instalação, as preferências alteradas são salvas em
~/.local/share/diolinux-theme/backup.json.
"""
import json, os, pathlib, shutil, subprocess, sys

from gi.repository import Gio, GLib

ROOT = pathlib.Path(__file__).resolve().parent
DATA = pathlib.Path(GLib.get_user_data_dir())
CONFIG = pathlib.Path(GLib.get_user_config_dir())
STATE = DATA / "diolinux-theme"
BACKUP = STATE / "backup.json"
UUID = "diolinux-glass@diolinux.com.br"
MENU = "diolinux-menu@diolinux.com.br"
THEMES = {"light": "Diolinux", "dark": "Diolinux-Dark"}
# origem no projeto -> destino; temas e ícones são gerados à parte.
COPIES = {f"extension/{UUID}": DATA / "cinnamon/extensions" / UUID, f"applet/{MENU}": DATA / "cinnamon/applets" / MENU,
          "fonts": DATA / "fonts/diolinux", "wallpapers": DATA / "backgrounds/diolinux"}
INSTALLED = [DATA / "themes/Diolinux", DATA / "themes/Diolinux-Dark", DATA / "icons/Diolinux", *COPIES.values()]
GTK_CSS = CONFIG / "gtk-3.0/gtk.css"
COLORS_DIR = pathlib.Path("/usr/share/folder-color-switcher/colors.d")
MARK = ("/* >>> diolinux-theme */\n", "/* <<< diolinux-theme */\n")

CINNAMON, IFACE = "org.cinnamon", "org.cinnamon.desktop.interface"
# Chaves que o tema altera e que são salvas e restauradas.
KEYS = [(CINNAMON, k) for k in ("enabled-extensions", "enabled-applets", "panels-height", "panel-zone-icon-sizes")] + [
    ("org.cinnamon.theme", "name"), (IFACE, "gtk-theme"), (IFACE, "icon-theme"), (IFACE, "font-name"),
    ("org.cinnamon.desktop.wm.preferences", "titlebar-font"), ("org.nemo.desktop", "font"),
    ("org.cinnamon.desktop.background", "picture-uri"), ("org.x.apps.portal", "color-scheme")]
CENTERED = (MENU, "separator@cinnamon.org", "grouped-window-list@cinnamon.org")
PANEL_HEIGHT = 58
ICON_SIZE = 32


def setting(schema, key):
    source = Gio.SettingsSchemaSource.get_default().lookup(schema, True)
    return Gio.Settings.new(schema) if source and source.has_key(key) else None


def put(schema, key, value):
    """Grava um valor Python (texto ou lista de textos), se a chave existir."""
    s = setting(schema, key)
    if s:
        s.set_strv(key, value) if isinstance(value, list) else s.set_string(key, value)


def save_backup():
    if BACKUP.exists():
        return    # reinstalar não pode trocar o original pelo nosso
    # None = chave no valor padrão; na volta, será redefinida em vez de fixada.
    data = {}
    for schema, key in KEYS:
        s = setting(schema, key)
        if s:
            value = s.get_user_value(key)
            data[f"{schema} {key}"] = value.print_(True) if value else None
    STATE.mkdir(parents=True, exist_ok=True)
    BACKUP.write_text(json.dumps(data, indent=1))


def restore_backup():
    if not BACKUP.exists():
        return
    for name, value in json.loads(BACKUP.read_text()).items():
        schema, key = name.split()
        s = setting(schema, key)
        if s:
            s.set_value(key, GLib.Variant.parse(None, value, None, None)) if value else s.reset(key)


def set_user_css(css):
    """Mantém nosso bloco no gtk.css do usuário sem tocar no resto dele."""
    text = GTK_CSS.read_text() if GTK_CSS.exists() else ""
    if MARK[0] in text and MARK[1] in text:
        text = text[:text.index(MARK[0])] + text[text.index(MARK[1]) + len(MARK[1]):]
    if css:
        text += MARK[0] + css + MARK[1]
    if text:
        GTK_CSS.parent.mkdir(parents=True, exist_ok=True)
        GTK_CSS.write_text(text)
    elif GTK_CSS.exists():
        GTK_CSS.unlink()


def set_mode(mode):
    theme = THEMES[mode]
    put("org.cinnamon.theme", "name", theme)
    put(IFACE, "gtk-theme", theme)
    put("org.x.apps.portal", "color-scheme", f"prefer-{mode}")
    put("org.cinnamon.desktop.background", "picture-uri",
        (DATA / f"backgrounds/diolinux/diolinux-{mode}.jpg").as_uri())


def set_layout():
    """Troca o menu, centraliza-o com as janelas e aumenta o painel principal."""
    s = Gio.Settings.new(CINNAMON)
    applets, order = [], 0
    for entry in s.get_strv("enabled-applets"):
        parts = entry.split(":")
        if parts[3] == "menu@cinnamon.org":
            parts[3] = MENU
        if parts[0] == "panel1" and parts[1] == "left" and parts[3] in CENTERED:
            if parts[3].startswith("separator"):
                continue
            parts[1], parts[2] = "center", str(order)
            order += 1
        applets.append(":".join(parts))
    s.set_strv("enabled-applets", applets)
    s.set_strv("panels-height", [f"1:{PANEL_HEIGHT}" if h.startswith("1:") else h for h in s.get_strv("panels-height")])
    sizes = json.loads(s.get_string("panel-zone-icon-sizes"))
    for zone in sizes:
        if zone.get("panelId") == 1:
            zone.update(left=ICON_SIZE, center=ICON_SIZE)
    s.set_string("panel-zone-icon-sizes", json.dumps(sizes))


def install(mode):
    save_backup()
    subprocess.run([sys.executable, ROOT / "tools/build-theme.py", DATA], check=True, stdout=subprocess.DEVNULL)
    for src, dest in COPIES.items():
        shutil.rmtree(dest, ignore_errors=True)
        shutil.copytree(ROOT / src, dest)
    subprocess.run(["fc-cache", "-f", DATA / "fonts"], check=False)
    set_user_css((ROOT / "theme/user-gtk-3.0.css").read_text())
    shutil.copy2(__file__, STATE / "installer.py")    # permite alternar e remover depois

    put(IFACE, "icon-theme", "Diolinux")
    put(IFACE, "font-name", "Inter Variable 10")
    put("org.cinnamon.desktop.wm.preferences", "titlebar-font", "Inter Variable Semi-Bold 10")
    put("org.nemo.desktop", "font", "Inter Variable 10")
    set_mode(mode)
    set_layout()
    s = Gio.Settings.new(CINNAMON)
    s.set_strv("enabled-extensions", [e for e in s.get_strv("enabled-extensions") if e != UUID] + [UUID])


def uninstall():
    restore_backup()
    set_user_css("")
    Gio.Settings.sync()
    for path in INSTALLED + [STATE]:
        shutil.rmtree(path, ignore_errors=True)
    subprocess.run(["fc-cache", "-f"], check=False)


def folder_colors(remove=False):
    """Registra o tema de ícones no folder-color-switcher (exige root).

    A extensão do Nemo só mostra as cores para temas listados nesta pasta do
    sistema. Copiamos a lista do Mint-Y, que é de onde vêm as nossas pastas.
    """
    target = COLORS_DIR / "Diolinux.json"
    if remove:
        target.unlink(missing_ok=True)
    elif COLORS_DIR.is_dir():
        styles = json.loads((COLORS_DIR / "Mint-Y.json").read_text())["styles"]
        icons = next(s for s in styles if s["name"] == "Mint-Y")["icon-themes"]
        entry = {"name": "Blue", "color": "#5294e2", "theme": "Diolinux"}
        target.write_text(json.dumps({"styles": [{"name": "Diolinux", "icon-themes":
            [entry] + [i for i in icons if i["theme"] != "Mint-Y-Blue"]}]}, indent=2))


def main(argv):
    action, mode = (argv + ["", ""])[:2]
    if action == "install" and mode in ("", "light", "dark"):
        install(mode or "dark")
    elif action == "mode" and mode in THEMES:
        set_mode(mode)
    elif action == "folder-colors" and mode in ("", "remove"):
        folder_colors(mode == "remove")
    elif action == "uninstall" and not mode:
        uninstall()
    else:
        sys.exit(__doc__)
    Gio.Settings.sync()


if __name__ == "__main__":
    main(sys.argv[1:])
