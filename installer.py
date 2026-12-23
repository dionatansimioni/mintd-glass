#!/usr/bin/env python3
"""Instala, alterna e remove o tema MintD Glass. Só usa a pasta do usuário,
exceto por system, que é opcional.

    installer.py install [light|dark]   instala (ou atualiza) e ativa
    installer.py mode light|dark        alterna claro/escuro
    installer.py system [remove]        (root) tema para os apps que pedem senha
                                        e menu de cores de pastas do Nemo
    installer.py uninstall              remove tudo e restaura as preferências
    installer.py has-system             sai com 0 se há arquivos do system

Antes da primeira instalação, as preferências alteradas são salvas em
~/.local/share/mintd-glass/backup.json.
"""
import functools, json, os, pathlib, re, shutil, struct, subprocess, sys, tempfile, time

from gi.repository import Gio, GLib

ROOT = pathlib.Path(__file__).resolve().parent
DATA = pathlib.Path(GLib.get_user_data_dir())
CONFIG = pathlib.Path(GLib.get_user_config_dir())
STATE = DATA / "mintd-glass"
BACKUP = STATE / "backup.json"
UUID = "mintd-glass@diolinux.com.br"
MENU = "mintd-menu@diolinux.com.br"
THEMES = {"light": "MintD-Glass", "dark": "MintD-Glass-Dark"}
HOME = pathlib.Path.home()
GTK3_CSS, GTK4_CSS = CONFIG / "gtk-3.0/gtk.css", CONFIG / "gtk-4.0/gtk.css"
# Permissão de leitura para os Flatpaks, inclusive os instalados no futuro.
FLATPAK_OVERRIDE = DATA / "flatpak/overrides/global"
FLATPAK_PATHS = ["~/.themes:ro", "xdg-config/gtk-3.0:ro", "xdg-config/gtk-4.0:ro"]
# Programas abertos como administrador não enxergam a pasta do usuário.
SYSTEM = pathlib.Path("/usr/local/share")
COLORS_DIR = pathlib.Path("/usr/share/folder-color-switcher/colors.d")
MARK = ("/* >>> mintd-glass */\n", "/* <<< mintd-glass */\n")

# Até a versão 0.1 o projeto se chamava Diolinux. Ver adopt_old_name().
OLD_STATE = "diolinux-theme"
OLD_MARK = ("/* >>> diolinux-theme */\n", "/* <<< diolinux-theme */\n")
OLD_UUIDS = {"diolinux-glass@diolinux.com.br": UUID, "diolinux-menu@diolinux.com.br": MENU}

CINNAMON, IFACE = "org.cinnamon", "org.cinnamon.desktop.interface"
BACKGROUND = "org.cinnamon.desktop.background"
# Chaves que o tema altera e que são salvas e restauradas.
KEYS = [(CINNAMON, k) for k in ("enabled-extensions", "enabled-applets", "panels-height", "panel-zone-icon-sizes")] + [
    ("org.cinnamon.theme", "name"), (IFACE, "gtk-theme"), (IFACE, "icon-theme"), (IFACE, "font-name"),
    ("org.cinnamon.desktop.wm.preferences", "titlebar-font"), ("org.nemo.desktop", "font"),
    (BACKGROUND, "picture-uri"), (BACKGROUND, "picture-uri-list"), ("org.x.apps.portal", "color-scheme"),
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
            value = value.print_(True) if value else None
            # Ao atualizar, uma chave nova pode já ter o nosso papel de parede.
            ours = value and any(f"/backgrounds/{name}/" in value for name in ("mintd-glass", "diolinux"))
            data[f"{schema} {key}"] = None if ours else value
    STATE.mkdir(parents=True, exist_ok=True)
    BACKUP.write_text(json.dumps(data, indent=1))


def restore_backup():
    if not BACKUP.exists():
        return
    data = json.loads(BACKUP.read_text())
    if data.get(f"{BACKGROUND} picture-uri-list"):
        # O Cinnamon 6.8 passa picture-uri para a lista e o esvazia. Voltar ao valor
        # padrão contaria como um novo pedido e substituiria a lista restaurada.
        data[f"{BACKGROUND} picture-uri"] = "''"
    for name, value in data.items():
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
        DATA / "icons/MintD-Glass": build / "icons/MintD-Glass",
        DATA / "velocitty/palettes/MintD-Glass.palette": build / "MintD-Glass.palette",
        DATA / "fonts/mintd-glass": ROOT / "fonts",
        DATA / "backgrounds/mintd-glass": ROOT / "wallpapers",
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
    files.update({SYSTEM / "icons/MintD-Glass": build / "icons/MintD-Glass", SYSTEM / "fonts/mintd-glass": ROOT / "fonts"})
    # A extensão do Nemo só mostra as cores para temas listados nesta pasta do
    # sistema. Copiamos a lista do Mint-Y, que é de onde vêm as nossas pastas.
    if color_list():
        files[COLORS_DIR / "MintD-Glass.json"] = json.dumps(
            {"styles": [{"name": "MintD-Glass", "icon-themes": color_list()}]}, indent=2).encode()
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
        ours = any(name in path.name.lower() for name in ("mintd", "diolinux")) and ".." not in path.parts and any(r in path.parents for r in self.roots)
        if not ours:
            print(f"Aviso: {path} não parece ser do tema e foi mantido.", file=sys.stderr)
        elif path.is_symlink() or path.is_file():
            path.unlink()
        elif path.is_dir():
            shutil.rmtree(path)


def adopt_old_name():
    """Traz para o nome atual uma instalação feita como Diolinux.

    Leva junto o backup das preferências originais, sem o qual a desinstalação
    restauraria o tema antigo, e as opções do menu e da extensão. Os arquivos
    antigos saem no próximo deploy ou remove, pelo registro.
    """
    old = DATA / OLD_STATE
    if old.is_dir() and not STATE.exists():
        old.rename(STATE)
    for path in (GTK3_CSS, GTK4_CSS):
        if path.exists() and OLD_MARK[0] in path.read_text():
            path.write_text(path.read_text().replace(OLD_MARK[0], MARK[0]).replace(OLD_MARK[1], MARK[1]))
    spices = CONFIG / "cinnamon/spices"
    for before, now in OLD_UUIDS.items():
        if (spices / before).is_dir() and not (spices / now).exists():
            shutil.copytree(spices / before, spices / now)
            for file in (spices / now).glob(f"{before}.json"):
                file.rename(file.with_name(f"{now}.json"))


def switch_old_xlets():
    """Troca o menu e a extensão antigos pelos atuais, que já precisam estar no
    disco: um Cinnamon em execução os carrega na hora."""
    s = Gio.Settings.new(CINNAMON)
    for key in ("enabled-applets", "enabled-extensions"):
        values = s.get_strv(key)
        renamed = [functools.reduce(lambda v, pair: v.replace(*pair), OLD_UUIDS.items(), v) for v in values]
        if renamed != values:
            s.set_strv(key, renamed)


def forget_old_options():
    for uuid in OLD_UUIDS:
        shutil.rmtree(CONFIG / "cinnamon/spices" / uuid, ignore_errors=True)


def user_deployment():
    old = [mo for uuid in (UUID, MENU) for mo in DATA.glob(f"locale/*/LC_MESSAGES/{uuid}.mo")]
    renamed = [HOME / ".themes/Diolinux", HOME / ".themes/Diolinux-Dark", DATA / "icons/Diolinux",
               DATA / "velocitty/palettes/Diolinux.palette", DATA / "fonts/diolinux", DATA / "backgrounds/diolinux",
               DATA / "cinnamon/extensions/diolinux-glass@diolinux.com.br", DATA / "cinnamon/applets/diolinux-menu@diolinux.com.br",
               *(mo for uuid in OLD_UUIDS for mo in DATA.glob(f"locale/*/LC_MESSAGES/{uuid}.mo"))]
    return Deployment(STATE / "installed.json", [HOME / ".themes", DATA], {*user_files(), *old, *renamed})


def system_deployment():
    return Deployment(SYSTEM / "mintd-glass/installed.json", [SYSTEM, COLORS_DIR],
                      {*system_files(), COLORS_DIR / "MintD-Glass.json", COLORS_DIR / "Diolinux.json",
                       *(SYSTEM / p for p in ("themes/Diolinux", "themes/Diolinux-Dark", "icons/Diolinux", "fonts/diolinux"))})


def build_theme(folder):
    """Gera em `folder`: themes/, icons/, gtk4-<modo>.css e MintD-Glass.palette."""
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
    put("org.x.velocitty", "palette", "MintD-Glass")
    put("org.x.velocitty", "color-scheme", mode)
    put(BACKGROUND, "picture-uri",
        (DATA / f"backgrounds/mintd-glass/mintd-{mode}.jpg").as_uri())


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
    adopt_old_name()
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

    put(IFACE, "icon-theme", "MintD-Glass")
    put(IFACE, "font-name", "Inter Variable 10")
    put("org.cinnamon.desktop.wm.preferences", "titlebar-font", "Inter Variable Semi-Bold 10")
    put("org.nemo.desktop", "font", "Inter Variable 10")
    reload_gtk(THEMES[mode])
    set_mode(mode)
    switch_old_xlets()
    set_layout()
    s = Gio.Settings.new(CINNAMON)
    s.set_strv("enabled-extensions", [e for e in s.get_strv("enabled-extensions") if e != UUID] + [UUID])
    Gio.Settings.sync()
    refresh_session()
    forget_old_options()


def uninstall():
    adopt_old_name()
    restore_backup()
    set_user_css(GTK3_CSS, "")
    set_user_css(GTK4_CSS, "")
    set_flatpak_access(False)
    Gio.Settings.sync()
    user_deployment().remove()
    forget_old_options()
    shutil.rmtree(STATE, ignore_errors=True)
    subprocess.run(["fc-cache", "-f"], check=False)


def install_system(remove=False):
    """Copia temas, ícones e fonte para todo o sistema (exige root).

    Gera tudo de novo em vez de copiar da pasta do usuário: nada do que o root
    vai ler depende de arquivos que outro programa possa ter alterado.
    """
    if remove:
        system_deployment().remove()
        shutil.rmtree(SYSTEM / "mintd-glass", ignore_errors=True)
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
    return [dict(i, theme="MintD-Glass") if i["theme"] == "Mint-Y-Blue" else i for i in icons]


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
