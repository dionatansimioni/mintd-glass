#!/usr/bin/env python3
"""Instala, alterna e remove o tema Diolinux. Só usa a pasta do usuário,
exceto por system, que é opcional.

    installer.py install [light|dark]   instala (ou atualiza) e ativa
    installer.py mode light|dark        alterna claro/escuro
    installer.py system [remove]        (root) tema para os apps que pedem senha
                                        e menu de cores de pastas do Nemo
    installer.py uninstall              remove tudo e restaura as preferências
    installer.py has-system             sai com 0 se há arquivos do system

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
HOME = pathlib.Path.home()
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


def user_files(build=None):
    """O que vai para a pasta do usuário: {destino: origem}. Um conteúdo em bytes
    é gravado como arquivo. Sem `build`, a pasta do gerador, só os destinos valem.

    Esta lista e a de system_files são a única fonte: instalar, atualizar e
    remover se guiam por elas.
    """
    build = pathlib.Path(build or ROOT)
    # ~/.themes, e não ~/.local/share/themes: é o único local que o GTK dentro de
    # um Flatpak também procura.
    files = {HOME / ".themes" / name: build / "themes" / name for name in THEMES.values()}
    files.update({
        DATA / "icons/Diolinux": build / "icons/Diolinux",
        DATA / "velocitty/palettes/Diolinux.palette": build / "Diolinux.palette",
        DATA / "fonts/diolinux": ROOT / "fonts",
        DATA / "backgrounds/diolinux": ROOT / "wallpapers",
        DATA / "cinnamon/extensions" / UUID: ROOT / "extension" / UUID,
        DATA / "cinnamon/applets" / MENU: ROOT / "applet" / MENU,
    })
    for kind, uuid in (("extension", UUID), ("applet", MENU)):
        for po in sorted((ROOT / kind / uuid / "po").glob("*.po")):
            files[DATA / "locale" / po.stem / "LC_MESSAGES" / f"{uuid}.mo"] = compile_po(po.read_text())
    return files


def system_files(build=None):
    """O que os programas de administrador precisam, para todo o sistema."""
    build = pathlib.Path(build or ROOT)
    files = {SYSTEM / "themes" / name: build / "themes" / name for name in THEMES.values()}
    files.update({SYSTEM / "icons/Diolinux": build / "icons/Diolinux", SYSTEM / "fonts/diolinux": ROOT / "fonts"})
    # A extensão do Nemo só mostra as cores para temas listados nesta pasta do
    # sistema. Copiamos a lista do Mint-Y, que é de onde vêm as nossas pastas.
    if color_list():
        files[COLORS_DIR / "Diolinux.json"] = json.dumps(
            {"styles": [{"name": "Diolinux", "icon-themes": color_list()}]}, indent=2).encode()
    return files


class Deployment:
    """Conjunto de arquivos instalados, com um registro do que foi para o disco.

    O registro permite apagar o que uma versão nova deixou de usar. roots: as
    pastas em que se instala; nada fora delas é apagado, nem nelas o que não for
    nosso, mesmo que o registro diga o contrário.
    """

    def __init__(self, record, roots, known):
        self.record, self.roots = record, roots
        self._known = known    # destinos de antes de haver registro

    def installed(self):
        try:
            return [pathlib.Path(p) for p in json.loads(self.record.read_text())]
        except (OSError, ValueError):
            return [p for p in self._known if os.path.lexists(p)]

    def deploy(self, files):
        before = self.installed()
        # Antes de copiar, e com a soma dos dois: se algo falhar no meio, ainda
        # se sabe tudo o que pode estar no disco.
        self._write({*before, *files})
        for dest, source in files.items():
            self._delete(dest)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(source, bytes):
                dest.write_bytes(source)
            elif source.is_dir():
                shutil.copytree(source, dest, symlinks=True)
            else:
                shutil.copyfile(source, dest)
        for path in before:
            if path not in files:
                self._delete(path)
        self._write(files)

    def remove(self):
        for path in self.installed():
            self._delete(path)
        self.record.unlink(missing_ok=True)

    def _write(self, paths):
        self.record.parent.mkdir(parents=True, exist_ok=True)
        self.record.write_text(json.dumps(sorted(map(str, paths)), indent=1))

    def _delete(self, path):
        ours = "diolinux" in path.name.lower() and ".." not in path.parts and any(r in path.parents for r in self.roots)
        if not ours:
            print(f"Aviso: {path} não parece ser do tema e foi mantido.", file=sys.stderr)
        elif path.is_symlink() or path.is_file():
            path.unlink()
        elif path.is_dir():
            shutil.rmtree(path)


def user_deployment():
    old = [mo for uuid in (UUID, MENU) for mo in DATA.glob(f"locale/*/LC_MESSAGES/{uuid}.mo")]
    return Deployment(STATE / "installed.json", [HOME / ".themes", DATA], {*user_files(), *old})


def system_deployment():
    return Deployment(SYSTEM / "diolinux-theme/installed.json", [SYSTEM, COLORS_DIR],
                      {*system_files(), COLORS_DIR / "Diolinux.json"})


def build_theme(folder):
    """Gera em `folder`: themes/, icons/, gtk4-<modo>.css e Diolinux.palette."""
    subprocess.run([sys.executable, ROOT / "tools/build-theme.py", folder], check=True, stdout=subprocess.DEVNULL)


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
    with tempfile.TemporaryDirectory() as tmp:
        build_theme(tmp)
        user_deployment().deploy(user_files(tmp))
        for name in THEMES:    # set_mode escolhe entre eles, também depois
            shutil.copyfile(pathlib.Path(tmp, f"gtk4-{name}.css"), STATE / f"gtk4-{name}.css")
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
    user_deployment().remove()
    shutil.rmtree(STATE, ignore_errors=True)
    subprocess.run(["fc-cache", "-f"], check=False)


def install_system(remove=False):
    """Copia temas, ícones e fonte para todo o sistema (exige root).

    Gera tudo de novo em vez de copiar da pasta do usuário: nada do que o root
    vai ler depende de arquivos que outro programa possa ter alterado.
    """
    if remove:
        system_deployment().remove()
        shutil.rmtree(SYSTEM / "diolinux-theme", ignore_errors=True)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            build_theme(tmp)
            system_deployment().deploy(system_files(tmp))
    subprocess.run(["fc-cache", "-f", SYSTEM / "fonts"], check=False)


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


def main(argv):
    action, mode = (argv + ["", ""])[:2]
    if action == "install" and mode in ("", "light", "dark"):
        install(mode or "dark")
    elif action == "mode" and mode in THEMES:
        set_mode(mode)
    elif action == "system" and mode in ("", "remove"):
        os.umask(0o022)
        install_system(mode == "remove")
        return
    elif action == "has-system" and not mode:
        sys.exit(not system_deployment().installed())
    elif action == "uninstall" and not mode:
        uninstall()
    else:
        sys.exit(__doc__)
    Gio.Settings.sync()


if __name__ == "__main__":
    main(sys.argv[1:])
