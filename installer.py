#!/usr/bin/env python3
"""Instala, alterna e remove o tema Diolinux. Só usa a pasta do usuário,
exceto por system, que é opcional.

    installer.py install [light|dark]   instala (ou atualiza) e ativa
    installer.py mode light|dark        alterna claro/escuro
    installer.py system [remove]        (root) tema para os apps que pedem senha
                                        e menu de cores de pastas do Nemo
    installer.py uninstall              remove tudo e restaura as preferências

Antes da primeira instalação, as preferências alteradas são salvas em
~/.local/share/diolinux-theme/backup.json.
"""
import json, os, pathlib, re, shutil, struct, subprocess, sys, tempfile, time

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
TERMINAL = DATA / "velocitty/palettes/Diolinux.palette"
HOME = pathlib.Path.home()
# ~/.themes, e não ~/.local/share/themes: é o único local que o GTK dentro de um
# Flatpak também procura.
INSTALLED = [HOME / ".themes/Diolinux", HOME / ".themes/Diolinux-Dark", DATA / "icons/Diolinux", *COPIES.values()]
GTK3_CSS, GTK4_CSS = CONFIG / "gtk-3.0/gtk.css", CONFIG / "gtk-4.0/gtk.css"
# Permissão de leitura para os Flatpaks, inclusive os instalados no futuro.
FLATPAK_OVERRIDE = DATA / "flatpak/overrides/global"
FLATPAK_PATHS = ["~/.themes:ro", "xdg-config/gtk-3.0:ro", "xdg-config/gtk-4.0:ro"]
# Programas abertos como administrador não enxergam a pasta do usuário.
SYSTEM = pathlib.Path("/usr/local/share")
COLORS_DIR = pathlib.Path("/usr/share/folder-color-switcher/colors.d")
MARK = ("/* >>> diolinux-theme */\n", "/* <<< diolinux-theme */\n")

CINNAMON, IFACE = "org.cinnamon", "org.cinnamon.desktop.interface"
# Chaves que o tema altera e que são salvas e restauradas.
KEYS = [(CINNAMON, k) for k in ("enabled-extensions", "enabled-applets", "panels-height", "panel-zone-icon-sizes")] + [
    ("org.cinnamon.theme", "name"), (IFACE, "gtk-theme"), (IFACE, "icon-theme"), (IFACE, "font-name"),
    ("org.cinnamon.desktop.wm.preferences", "titlebar-font"), ("org.nemo.desktop", "font"),
    ("org.cinnamon.desktop.background", "picture-uri"), ("org.x.apps.portal", "color-scheme"),
    ("org.x.velocitty", "palette"), ("org.x.velocitty", "color-scheme")]
WINDOW_LIST = "grouped-window-list@cinnamon.org"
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
    # Reinstalar não pode trocar o original pelo nosso; só acrescenta as chaves
    # que uma versão anterior do tema ainda não alterava.
    data = json.loads(BACKUP.read_text()) if BACKUP.exists() else {}
    # None = chave no valor padrão; na volta, será redefinida em vez de fixada.
    for schema, key in KEYS:
        if f"{schema} {key}" in data:
            continue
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


def locale_files():
    """Traduções dos xlets: origem .po -> destino .mo."""
    for folder, uuid in ((f"extension/{UUID}", UUID), (f"applet/{MENU}", MENU)):
        for po in sorted((ROOT / folder / "po").glob("*.po")):
            yield po, DATA / "locale" / po.stem / "LC_MESSAGES" / f"{uuid}.mo"


def compile_po(text):
    """Equivale a um msgfmt simples, que nem toda instalação do Mint tem."""
    entries = {}
    for block in re.split(r"\n\s*\n", text.strip()):
        found = re.search(r"^msgid (.*?)^msgstr (.*)", block, re.S | re.M)
        if found:
            key, value = ("".join(json.loads(q) for q in re.findall(r'"(?:[^"\\]|\\.)*"', part)) for part in found.groups())
            entries[key.encode()] = value.encode()
    keys = sorted(entries)
    ids, strs = b"\0".join(keys) + b"\0", b"\0".join(entries[k] for k in keys) + b"\0"
    table, start = {0: b"", 1: b""}, 28 + 16 * len(keys)
    for which, items, base in ((0, keys, start), (1, [entries[k] for k in keys], start + len(ids))):
        for item in items:
            table[which] += struct.pack("<II", len(item), base)
            base += len(item) + 1
    head = struct.pack("<7I", 0x950412DE, 0, len(keys), 28, 28 + 8 * len(keys), 0, 0)
    return head + table[0] + table[1] + ids + strs


def set_user_css(path, css):
    """Mantém nosso bloco em um gtk.css do usuário sem tocar no resto dele."""
    text = path.read_text() if path.exists() else ""
    if MARK[0] in text and MARK[1] in text:
        text = text[:text.index(MARK[0])] + text[text.index(MARK[1]) + len(MARK[1]):]
    if css:
        text += MARK[0] + css + MARK[1]
    if text:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    elif path.exists():
        path.unlink()


def set_flatpak_access(enable):
    """Acrescenta ou retira só as nossas entradas das permissões globais."""
    if enable and not shutil.which("flatpak"):
        return
    keys = GLib.KeyFile()
    if FLATPAK_OVERRIDE.exists():
        keys.load_from_file(str(FLATPAK_OVERRIDE), GLib.KeyFileFlags.KEEP_COMMENTS)
    elif not enable:
        return
    try:
        current = [p for p in keys.get_string("Context", "filesystems").split(";") if p]
    except GLib.Error:
        current = []
    paths = [p for p in current if p not in FLATPAK_PATHS] + (FLATPAK_PATHS if enable else [])
    if paths:
        keys.set_string("Context", "filesystems", ";".join(paths) + ";")
    elif current:
        keys.remove_key("Context", "filesystems")
        if not keys.get_keys("Context")[0]:
            keys.remove_group("Context")
    if keys.get_groups()[0]:
        FLATPAK_OVERRIDE.parent.mkdir(parents=True, exist_ok=True)
        keys.save_to_file(str(FLATPAK_OVERRIDE))
    else:
        FLATPAK_OVERRIDE.unlink(missing_ok=True)


def reload_gtk(theme):
    """Faz os apps GTK3 abertos relerem o tema: eles só reagem à troca do nome.

    Sem isso, a área de trabalho e o portal de arquivos, que ficam abertos a
    sessão inteira, manteriam a versão antiga até o próximo login.
    """
    for schema in (IFACE, "org.gnome.desktop.interface"):
        s = setting(schema, "gtk-theme")
        if s and s.get_string("gtk-theme") == theme:
            s.set_string("gtk-theme", "Mint-Y")
            Gio.Settings.sync()
            time.sleep(0.4)    # trocas imediatas seriam vistas como uma só
            s.set_string("gtk-theme", theme)
            Gio.Settings.sync()


def set_mode(mode):
    theme = THEMES[mode]
    set_user_css(GTK4_CSS, (STATE / f"gtk4-{mode}.css").read_text())
    put("org.cinnamon.theme", "name", theme)
    put(IFACE, "gtk-theme", theme)
    put("org.x.apps.portal", "color-scheme", f"prefer-{mode}")
    put("org.x.velocitty", "palette", "Diolinux")
    put("org.x.velocitty", "color-scheme", mode)
    put("org.cinnamon.desktop.background", "picture-uri",
        (DATA / f"backgrounds/diolinux/diolinux-{mode}.jpg").as_uri())


def panel_height():
    """Barra mais a margem de cada lado. Múltiplos de 4 dão pixels inteiros em
    125%, 150% e 175%, o que mantém os realces centralizados."""
    metrics = json.loads((ROOT / "theme/metrics.json").read_text())
    return metrics["panel_bar"] + 2 * metrics["panel_margin"]


def set_layout():
    """Menu à esquerda, janelas no centro e painel principal mais alto."""
    s = Gio.Settings.new(CINNAMON)
    applets = []
    for entry in s.get_strv("enabled-applets"):
        parts = entry.split(":")
        if parts[3] == "menu@cinnamon.org":
            parts[3] = MENU
        if parts[0] == "panel1" and parts[3] == MENU:
            parts[1:3] = "left", "0"
        elif parts[0] == "panel1" and parts[3] == WINDOW_LIST:
            parts[1:3] = "center", "0"
        elif parts[:2] == ["panel1", "left"] and parts[3] == "separator@cinnamon.org":
            continue    # separava o menu das janelas, que agora estão no centro
        applets.append(":".join(parts))
    s.set_strv("enabled-applets", applets)
    s.set_strv("panels-height", [f"1:{panel_height()}" if h.startswith("1:") else h for h in s.get_strv("panels-height")])
    sizes = json.loads(s.get_string("panel-zone-icon-sizes"))
    for zone in sizes:
        if zone.get("panelId") == 1:
            zone.update(left=ICON_SIZE, center=ICON_SIZE)
    s.set_string("panel-zone-icon-sizes", json.dumps(sizes))


def refresh_session():
    """Faz um Cinnamon em execução recarregar o que já estava ativo antes."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        call = lambda method, args=None: bus.call_sync("org.Cinnamon", "/org/Cinnamon", "org.Cinnamon", method,
                                                       args, None, Gio.DBusCallFlags.NO_AUTO_START, 10000, None)
        for uuid, kind in ((UUID, "EXTENSION"), (MENU, "APPLET")):
            if uuid in call("GetRunningXletUUIDs", GLib.Variant("(s)", (kind.lower(),))).unpack()[0]:
                call("ReloadXlet", GLib.Variant("(ss)", (uuid, kind)))
        call("ReloadTheme")
    except GLib.Error:
        pass    # Cinnamon não está em execução (ex.: instalação por outro terminal)


def install(mode):
    save_backup()
    subprocess.run([sys.executable, ROOT / "tools/build-theme.py", DATA], check=True, stdout=subprocess.DEVNULL)
    for name in THEMES.values():    # o gerador cria themes/ e icons/ em DATA
        target = HOME / ".themes" / name
        target.parent.mkdir(exist_ok=True)
        shutil.rmtree(target, ignore_errors=True)
        shutil.move(DATA / "themes" / name, target)
    for mode_name in THEMES:
        shutil.move(DATA / f"gtk4-{mode_name}.css", STATE / f"gtk4-{mode_name}.css")
    TERMINAL.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(DATA / TERMINAL.name, TERMINAL)
    for src, dest in COPIES.items():
        shutil.rmtree(dest, ignore_errors=True)
        shutil.copytree(ROOT / src, dest)
    for po, mo in locale_files():
        mo.parent.mkdir(parents=True, exist_ok=True)
        mo.write_bytes(compile_po(po.read_text()))
    subprocess.run(["fc-cache", "-f", DATA / "fonts"], check=False)
    set_user_css(GTK3_CSS, (ROOT / "theme/user-gtk-3.0.css").read_text() + swatch_css())
    set_flatpak_access(True)
    shutil.copy2(__file__, STATE / "installer.py")    # permite alternar e remover depois

    put(IFACE, "icon-theme", "Diolinux")
    put(IFACE, "font-name", "Inter Variable 10")
    put("org.cinnamon.desktop.wm.preferences", "titlebar-font", "Inter Variable Semi-Bold 10")
    put("org.nemo.desktop", "font", "Inter Variable 10")
    reload_gtk(THEMES[mode])
    set_mode(mode)
    set_layout()
    s = Gio.Settings.new(CINNAMON)
    s.set_strv("enabled-extensions", [e for e in s.get_strv("enabled-extensions") if e != UUID] + [UUID])
    Gio.Settings.sync()
    refresh_session()


def uninstall():
    restore_backup()
    set_user_css(GTK3_CSS, "")
    set_user_css(GTK4_CSS, "")
    set_flatpak_access(False)
    Gio.Settings.sync()
    for path in INSTALLED + [STATE]:
        shutil.rmtree(path, ignore_errors=True)
    TERMINAL.unlink(missing_ok=True)
    for uuid in (UUID, MENU):
        for mo in DATA.glob(f"locale/*/LC_MESSAGES/{uuid}.mo"):
            mo.unlink()
    subprocess.run(["fc-cache", "-f"], check=False)


def system_files(remove=False):
    """Copia temas, ícones e fonte para todo o sistema (exige root).

    Gera tudo de novo em vez de copiar da pasta do usuário: nada do que o root
    vai ler depende de arquivos que outro programa possa ter alterado.
    """
    themes = [SYSTEM / "themes" / name for name in THEMES.values()]
    icons, fonts = SYSTEM / "icons/Diolinux", SYSTEM / "fonts/diolinux"
    for path in [*themes, icons, fonts]:
        shutil.rmtree(path, ignore_errors=True)
    if not remove:
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, ROOT / "tools/build-theme.py", tmp], check=True, stdout=subprocess.DEVNULL)
            for path in themes:
                shutil.copytree(pathlib.Path(tmp, "themes", path.name), path, symlinks=True)
            shutil.copytree(pathlib.Path(tmp, "icons/Diolinux"), icons, symlinks=True)
        shutil.copytree(ROOT / "fonts", fonts)
    subprocess.run(["fc-cache", "-f", SYSTEM / "fonts"], check=False)
    if COLORS_DIR.is_dir():
        folder_colors(remove)


def color_list():
    """Cores de pastas do Mint-Y, com a primeira apontando para o nosso tema."""
    path = COLORS_DIR / "Mint-Y.json"
    if not path.exists():
        return []
    icons = next(s for s in json.loads(path.read_text())["styles"] if s["name"] == "Mint-Y")["icon-themes"]
    return [dict(i, theme="Diolinux") if i["theme"] == "Mint-Y-Blue" else i for i in icons]


def swatch_css():
    """Amostras redondas no menu de cores do Nemo.

    A extensão desenha cada amostra como uma imagem quadrada, que o CSS não
    recorta. Escondemos a imagem e pintamos o botão, na mesma ordem da lista
    (o primeiro botão é o de restaurar). A ordem é a mesma do Mint-Y original.
    """
    rules = []
    for n, icon in enumerate(color_list(), 2):
        button = f".folder-color-switcher-button:nth-child({n})"
        end = icon.get("color2", icon["color"])
        rules.append(f"{button} {{ background-image: linear-gradient(to bottom, {icon['color']}, {end}); }}\n"
                     f"{button} image {{ opacity: 0; }}\n")
    return "".join(rules)


def folder_colors(remove=False):
    """Registra o tema de ícones no folder-color-switcher (exige root).

    A extensão do Nemo só mostra as cores para temas listados nesta pasta do
    sistema. Copiamos a lista do Mint-Y, que é de onde vêm as nossas pastas.
    """
    target = COLORS_DIR / "Diolinux.json"
    if remove:
        target.unlink(missing_ok=True)
    elif color_list():
        target.write_text(json.dumps({"styles": [{"name": "Diolinux", "icon-themes": color_list()}]}, indent=2))


def main(argv):
    action, mode = (argv + ["", ""])[:2]
    if action == "install" and mode in ("", "light", "dark"):
        install(mode or "dark")
    elif action == "mode" and mode in THEMES:
        set_mode(mode)
    elif action == "system" and mode in ("", "remove"):
        os.umask(0o022)
        system_files(mode == "remove")
        return
    elif action == "uninstall" and not mode:
        uninstall()
    else:
        sys.exit(__doc__)
    Gio.Settings.sync()


if __name__ == "__main__":
    main(sys.argv[1:])
