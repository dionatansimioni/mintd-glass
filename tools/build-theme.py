#!/usr/bin/env python3
"""Gera os temas claro e escuro e os ícones a partir do Mint-Y instalado.

O Mint-Y (GPL-3+) cobre todos os widgets; trocamos a cor de destaque e
acrescentamos as camadas de theme/. Assim o tema acompanha o Mint.

Uso: tools/build-theme.py [DESTINO]   (padrão: dist; cria themes/ e icons/)
"""
import binascii, configparser, json, pathlib, re, shutil, struct, sys

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
SYSTEM = pathlib.Path("/usr/share/themes")
MINT_ACCENT = "#0c75de"
PARTS = {"cinnamon/cinnamon.css": "cinnamon.css", "gtk-3.0/gtk.css": "gtk-3.0.css",
         "gtk-3.0/gtk-dark.css": "gtk-3.0.css", "gtk-4.0/gtk.css": "gtk-4.0.css", "gtk-4.0/gtk-dark.css": "gtk-4.0.css"}


def render(template, colors):
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str({**METRICS, **colors}[m[1]]), template)


def recolor(text, accent):
    text = re.sub(re.escape(MINT_ACCENT), accent, text, flags=re.I)
    rgb = lambda h: ", ".join(str(int(h[i:i + 2], 16)) for i in (1, 3, 5))
    return text.replace(f"rgba({rgb(MINT_ACCENT)},", f"rgba({rgb(accent)},")


# Cinzas do Mint-Y -> tons do MintD Glass. As bordas quase pretas viram a borda
# suave da paleta; os fundos ganham o mesmo tom azulado das outras superfícies.
NEUTRALS = {
    "dark": {"#202023": "border", "#18181b": "border", "#050506": "border", "#080808": "border",
             "#222226": "#13161d", "#2e2e33": "#1a1d26", "#2c2c31": "#1a1d26", "#27272b": "#171a22", "#313136": "#20242e",
             "#333339": "#282c37", "#38383e": "#2f3440", "#44444c": "#3a404e", "#46464e": "#3a404e"},
    "light": {"#c8c8ce": "border", "#adadb5": "border"},
}


def soften(text, mode):
    """Troca os cinzas e os cantos quase retos (2 e 3px) do Mint-Y em CSS GTK."""
    for old, new in NEUTRALS[mode].items():
        text = re.sub(re.escape(old), PALETTE[mode].get(new, new), text, flags=re.I)
    return re.sub(r"(border-(?:[a-z]+-[a-z]+-)?radius:)([^;}]*)",
                  lambda m: m[1] + re.sub(r"\b[23]px", "8px", m[2]), text)


def recolor_png(path, accent):
    """Recolore PNGs indexados (interruptores, caixas de seleção) pela paleta.

    Cada cor muda na proporção do azul que contém, o que preserva o serrilhado.
    """
    old, new = ([int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in (MINT_ACCENT, accent))
    data, out, pos = path.read_bytes(), [], 8
    while pos < len(data):
        size, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = bytearray(data[pos + 8:pos + 8 + size])
        if kind == b"PLTE":
            for i in range(0, size, 3):
                part = max(0, min(1, (body[i + 2] - body[i]) / (old[2] - old[0])))
                for c in range(3):
                    body[i + c] = max(0, min(255, round(body[i + c] + part * (new[c] - old[c]))))
        out.append(struct.pack(">I", size) + kind + body + struct.pack(">I", binascii.crc32(kind + body)))
        pos += size + 12
    path.write_bytes(data[:8] + b"".join(out))


def split_alpha(color):
    r, g, b, a = re.findall(r"[\d.]+", color)
    return f"rgb({r},{g},{b})", a


def panel_svg(colors):
    """Barra flutuante: retângulo arredondado com a margem transparente em volta."""
    margin, radius = METRICS["panel_margin"], METRICS["panel_radius"]
    size = 2 * (margin + radius) + 32    # o meio é esticado pelo border-image
    fill, fa = split_alpha(colors["glass"])
    edge, ea = split_alpha(colors["glass_edge"])
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}">'
            f'<rect x="{margin + 0.5}" y="{margin + 0.5}" width="{size - 2 * margin - 1}" height="{size - 2 * margin - 1}" rx="{radius - 0.5}" fill="{fill}" fill-opacity="{fa}" '
            f'stroke="{edge}" stroke-opacity="{ea}"/></svg>\n')


def item_svg(colors, fill, mark):
    """Realce de um item do painel, recuado dentro da barra (panel_inset).

    O indicador usa a cor do texto, que contrasta com o vidro sobre qualquer
    wallpaper, e muda de forma: ponto (aberto) ou traço (em foco).
    """
    top, inset, bar = METRICS["panel_item"], METRICS["panel_inset"], METRICS["panel_bar"]
    box = dot = ""
    if fill:
        rgb, a = split_alpha(colors[fill])
        box = f'<rect x="1" y="{top}" width="38" height="{bar - 2 * inset}" rx="10" fill="{rgb}" fill-opacity="{a}"/>'
    if mark:
        dot = f'<rect x="{20 - mark / 2}" y="{top + bar - 2 * inset - 4}" width="{mark}" height="3" rx="1.5" fill="{colors["mark"]}"/>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="40" height="{METRICS["panel_height"]}">{box}{dot}</svg>\n'


SWITCHES = {"off": ("pressed", None), "on": ("accent", None), "on_selected": (None, "#ffffff"),
            "knob": (None, "#ffffff"), "knob_selected": ("accent", None)}


def switch_svg(colors, name, scale):
    """Trilho (44x22) ou botão (22x22) de um interruptor, com o dobro do tamanho em escala 2."""
    key, fill = SWITCHES[name]
    fill, alpha = (fill or colors[key]), "1"
    if fill.startswith("rgba"):
        fill, alpha = split_alpha(fill)
    knob = name.startswith("knob")
    w = 22 if knob else 44
    shape = (f'<circle cx="11" cy="11.6" r="8.2" fill="#000" fill-opacity="0.25"/><circle cx="11" cy="11" r="8" fill="{fill}"/>' if knob
             else f'<rect width="44" height="22" rx="11" fill="{fill}" fill-opacity="{alpha}"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w * scale}" height="{22 * scale}" viewBox="0 0 {w} 22">{shape}</svg>\n')


def add_switches(folder, mode):
    """Grava os desenhos em assets/ e devolve o CSS que aponta para eles."""
    css = {}
    for name in SWITCHES:
        files = [f"assets/mintd-{mode}-{name}{suffix}.svg" for suffix in ("", "@2")]
        for scale, file in enumerate(files, 1):
            (folder / file).write_text(switch_svg(PALETTE[mode], name, scale))
        css[f"switch_{name}"] = "-gtk-scaled({})".format(", ".join(f'url("{f}")' for f in files))
    return css


def terminal_palette():
    """Paleta do Velocitty, o terminal do Mint, com o vidro do tema.

    O fundo é transparente porque o app o pinta em três camadas sobrepostas; o
    vidro vem uma vez só, da janela (theme/gtk-4.0-user.css).
    """
    out = ["[Palette]", "Name=MintD-Glass"]
    for mode in ("light", "dark"):
        c = PALETTE[mode]
        base = "#%02x%02x%02x00" % tuple(int(v) for v in re.findall(r"\d+", split_alpha(c["glass"])[0]))
        out += ["", f"[{mode.title()}]", f"Foreground={c['fg']}", f"Background={base}", f"Titlebar={base}"]
        out += [f"Color{i}={v}" for i, v in enumerate(c["terminal"], 1)]
        out += [f"{k}={v}" for k, v in {"Admin": "#c01c28", "Remote": c["accent"], "Blue": c["accent"], "Turquoise": "#0a85a3",
                "Teal": "#216c69", "Green": "#238f22", "Red": "#a31e1e", "Purple": "#722fad", "Pink": "#ad2f6a",
                "Orange": "#ffa83d", "Yellow": "#efdf00"}.items()]
    return "\n".join(out) + "\n"


def gtk4_css(mode):
    return render((ROOT / "theme/gtk-4.0-user.css").read_text(), PALETTE[mode])


# Apps do próprio Mint, Cinnamon e GNOME ficam com o desenho do Mint-Y; os
# demais mostram o ícone original de quem os fez.
SYSTEM_APPS = re.compile(r"^(cs-|csd-|mint|cinnamon|nemo|xed|xviewer|xreader|xplayer|pix|sticky|webapp-manager|warpinator|"
    r"bulky|thingy|fingwit|clockenstein|org\.x\.|org\.gnome\.|gnome-|org\.nemo|system-|preferences-|utilities-|accessories-|"
    r"applications-|software-|synaptic|gdebi|gufw|blueman|bluetooth|baobab|file-roller|onboard|timeshift|driver-manager|"
    r"input-|ibus|gucharmap|simple-scan|redshift|seahorse|user-info|help-|alarm|calendar|office-calendar|text-editor|"
    r"accessories|multimedia-|printer|scanner|drive-|disk|usb|time-admin|network-|start-here|im-config|language)", re.I)


# O Mint-Y muda o desenho das pastas em 16px. Usar o de 32px mantém a aparência
# em qualquer zoom do Nemo. Valor: lado da imagem em pixels.
SMALL_FOLDERS = {"Mint-Y-Blue/places/16": 16, "Mint-Y-Blue/places/16@2x": 32}


def small_folders(original, source, target, size):
    target.mkdir()
    for icon in original.iterdir():
        better = source / icon.name
        if not better.exists():
            (target / icon.name).symlink_to(icon)
        elif size == 32:
            (target / icon.name).symlink_to(better)
        else:
            Image.open(better).convert("RGBA").resize((size, size), Image.LANCZOS).save(target / icon.name)


def build_icons(dest):
    """Tema de ícones: pastas e símbolos do Mint-Y, apps com o ícone original.

    Herdar do hicolor ANTES do Mint-Y faz cada app usar a própria marca. Como o
    hicolor também responde por nomes embutidos no GTK ("folder"), as pastas do
    Mint-Y que não são de apps são ligadas diretamente aqui.
    """
    out = dest / "MintD-Glass"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    dirs, sections, provided = [], [], set()
    for name in ("Mint-Y-Blue", "Mint-Y", "Adwaita"):
        src = SYSTEM.parent / "icons" / name
        index = configparser.ConfigParser(strict=False, interpolation=None)
        index.optionxform = str
        index.read(src / "index.theme")
        for d in index["Icon Theme"]["Directories"].strip(",").split(","):
            if name == "Mint-Y" and d.startswith("places"):
                continue    # verdes; as azuis já vieram do Mint-Y-Blue
            if name == "Mint-Y" and d.startswith("apps") and d in index and (src / d).is_dir():
                target = out / "apps" / d.split("/", 1)[1]
                target.mkdir(parents=True)
                for icon in (src / d).iterdir():
                    if SYSTEM_APPS.match(icon.name):
                        (target / icon.name).symlink_to(icon)
                dirs.append(d)
                sections.append(f"[{d}]\n" + "".join(f"{k}={v}\n" for k, v in index[d].items()))
                continue
            if not (src / d).is_dir() or d not in index or index[d].get("Context", "").lower() == "applications" or d.startswith("apps"):
                continue
            # O GTK soma as pastas de todas as cópias do tema (usuário e sistema). Com
            # outro nome, o "Adwaita/" completo de uma cópia antiga é ignorado.
            link = f"{'Extra' if name == 'Adwaita' else name}/{d}"
            (out / link).parent.mkdir(parents=True, exist_ok=True)
            if link in SMALL_FOLDERS:
                small_folders(src / d, src / "places/32", out / link, SMALL_FOLDERS[link])
            elif name == "Adwaita" and "symbolic" not in d:
                # Só completa o que falta: suas imagens escaláveis servem a qualquer
                # tamanho e venceriam as do Mint-Y nos zooms sem arquivo exato.
                (out / link).mkdir()
                for icon in (src / d).iterdir():
                    if icon.stem not in provided:
                        (out / link / icon.name).symlink_to(icon)
            else:
                (out / link).symlink_to(src / d)
            if name != "Adwaita":
                provided.update(icon.stem for icon in (src / d).iterdir())
            dirs.append(link)
            sections.append(f"[{link}]\n" + "".join(f"{k}={v}\n" for k, v in index[d].items()))
    (out / "index.theme").write_text(
        "[Icon Theme]\nName=MintD-Glass\nComment=Ícones originais dos apps com pastas e símbolos do Mint-Y\n"
        "Inherits=hicolor,Mint-Y-Blue,Mint-Y,Adwaita\nDirectories=" + ",".join(dirs) + "\n\n" + "\n".join(sections))
    return out


def build(colors, dest):
    base, out = SYSTEM / colors["base"], dest / colors["name"]
    if not base.is_dir():
        sys.exit(f"Tema base ausente: {base}. Instale o pacote mint-themes.")
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(base, out, symlinks=False, ignore=shutil.ignore_patterns("gtk-2.0", "openbox-3", "xfwm4", "metacity-1"))
    for f in out.rglob("*"):
        if f.suffix in (".css", ".svg"):
            f.write_text(recolor(f.read_text(), colors["accent"]))
        elif f.suffix == ".png" and f.parent.name == "assets":
            recolor_png(f, colors["accent"])
    for target, source in PARTS.items():
        f = out / target
        if not f.exists():
            continue
        # gtk-dark.css do tema claro atende apps que pedem a variante escura.
        c = PALETTE["dark"] if target.endswith("-dark.css") else colors
        if target.startswith("gtk"):
            mode = "dark" if c is PALETTE["dark"] else "light"
            f.write_text(soften(f.read_text(), mode))
            if target.startswith("gtk-3"):
                c = dict(c, **add_switches(f.parent, mode))
        with f.open("a") as fh:
            fh.write("\n" + render((ROOT / "theme" / source).read_text(), c))
    art = out / "cinnamon/mintd-glass"
    art.mkdir()
    (art / "panel.svg").write_text(panel_svg(colors))
    # nome: (fundo, largura do indicador de "em execução")
    for name, (fill, mark) in {"item": (None, 0), "item-running": (None, 6),
                               "item-hover": ("hover", 6), "item-focus": ("pressed", 16)}.items():
        (art / f"{name}.svg").write_text(item_svg(colors, fill, mark))
    for f in out.glob("libadwaita-*/gtk.css"):
        # Um só arquivo atende claro e escuro; ver gtk4_user_css.
        f.write_text(f.read_text() + "\n" + gtk4_css("light") +
                     "@media (prefers-color-scheme: dark) {\n" + gtk4_css("dark") + "}\n")
    (out / "index.theme").write_text(f"""[Desktop Entry]
Type=X-GNOME-Metatheme
Name={colors['name']}
Comment=Tema MintD Glass para Linux Mint, derivado do Mint-Y (GPL-3+)
Encoding=UTF-8

[X-GNOME-Metatheme]
GtkTheme={colors['name']}
IconTheme=MintD-Glass
CursorTheme=Bibata-Modern-Classic
ButtonLayout=:minimize,maximize,close
""")
    return out


PALETTE = json.loads((ROOT / "theme/palette.json").read_text())
METRICS = json.loads((ROOT / "theme/metrics.json").read_text())
METRICS["panel_height"] = METRICS["panel_bar"] + 2 * METRICS["panel_margin"]    # o ator do painel no Cinnamon
METRICS["panel_item"] = METRICS["panel_margin"] + METRICS["panel_inset"]        # do ator ao realce de um item
METRICS["panel_slice"] = METRICS["panel_margin"] + METRICS["panel_radius"] + 2  # quina do border-image
if __name__ == "__main__":
    dest = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist"
    (dest / "themes").mkdir(parents=True, exist_ok=True)
    for colors in PALETTE.values():
        print(build(colors, dest / "themes"))
    print(build_icons(dest / "icons"))
    for mode in PALETTE:    # para o gtk.css do usuário; o instalador troca conforme o modo
        (dest / f"gtk4-{mode}.css").write_text(gtk4_css(mode))
    (dest / "MintD-Glass.palette").write_text(terminal_palette())
