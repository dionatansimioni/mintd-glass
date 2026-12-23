#!/usr/bin/env python3
"""Monta os pacotes no formato do Cinnamon Spices. Ver docs/spices.md.

    tools/build-spices.py PASTA USUARIO_DO_GITHUB

Cria PASTA/{applets,extensions,themes}/<uuid>, cada uma no lugar de um dos
repositórios linuxmint/cinnamon-spices-*. O autor precisa ser a conta do GitHub
que vai abrir os pull requests.
"""
import json, pathlib, re, shutil, subprocess, sys, tempfile

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = ROOT / "docs/img"
UUIDS = {"applets": "mintd-menu@diolinux.com.br", "extensions": "mintd-glass@diolinux.com.br"}
SOURCES = {"applets": "applet", "extensions": "extension"}
THEMES = {
    "MintD-Glass": ("MintD Glass", "files-after-light", "Light"),
    "MintD-Glass-Dark": ("MintD Glass Dark", "files-after", "Dark"),
}
# As regras proíbem indicar downloads de fora do Spices: nenhum texto aponta para
# o instalador do projeto.
READMES = {
    "applets": """# MintD Menu

An application menu with the search field first, a large grid of favorites and
categories below it.

- Applications as a list or as a grid
- Symbolic or full-color category icons
- Opens at the panel or in the center of the screen
- Resizable by dragging its corner
- Custom icon and keyboard shortcut

Right-click the icon and choose **Configure** to change the options.
""",
    "extensions": """# MintD Glass

Real-time blur (frosted glass) and rounded corners for Cinnamon.

- Blur behind the panel, menus, tooltips and translucent windows. It shows what
  is actually there, including other windows, not just the wallpaper
- Rounded corners on every window, including the bottom ones
- Rounded window previews in the window list and Alt+Tab
- Dialogs no longer jump from one position to another while opening

Blur only shows through surfaces that are translucent, so it needs a theme with
translucent colors. With an opaque theme you still get the rounded corners.

Tested on Cinnamon 6.8 with Wayland.
""",
    "themes": """# {name}

{tone} translucent theme based on Mint-Y, with a floating panel and glass-like
surfaces in Cinnamon, GTK 3 and GTK 4 applications.

The theme provides the translucency. Blur is not something a Cinnamon theme can
do on its own: it takes an extension.

Derived from Mint-Y, by the Linux Mint team (GPL-3.0-or-later).
""",
}


def template(po):
    """Modelo de tradução (.pot) com as mesmas frases do .po."""
    head, *entries = po.split("\n\n")
    head = head.replace('"Language: pt_BR\\n"\n', "")
    return "\n\n".join([head, *(re.sub(r'^msgstr (".*"\n?)+', 'msgstr ""\n', e, flags=re.M).rstrip() for e in entries)]) + "\n"


def pack(root, uuid, author, readme, shot, **info):
    """Cria a parte comum e devolve a pasta que o Cinnamon instala."""
    root.mkdir(parents=True)
    (root / "info.json").write_text(json.dumps({"author": author, **info}, indent=4) + "\n")
    (root / "README.md").write_text(readme)
    Image.open(SHOTS / f"{shot}.webp").convert("RGB").resize((1280, 800), Image.LANCZOS).save(root / "screenshot.png", optimize=True)
    return root / "files" / uuid


def main(out, author):
    out = pathlib.Path(out)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} não está vazia.")
    for kind, uuid in UUIDS.items():
        files = pack(out / kind / uuid, uuid, author, READMES[kind], "menu-after")
        shutil.copytree(ROOT / SOURCES[kind] / uuid, files)
        (files / "po" / f"{uuid}.pot").write_text(template((files / "po/pt_BR.po").read_text()))
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, ROOT / "tools/build-theme.py", tmp], check=True, stdout=subprocess.DEVNULL)
        for uuid, (name, shot, tone) in THEMES.items():
            files = pack(out / "themes" / uuid, uuid, author, READMES["themes"].format(name=name, tone=tone), shot, name=name,
                         description=f"{tone} translucent glass theme for Cinnamon, GTK 3 and GTK 4, ready for blur. Based on Mint-Y.")
            shutil.copytree(pathlib.Path(tmp, "themes", uuid), files)
            index = files / "index.theme"    # os nossos ícones não vão junto
            index.write_text(index.read_text().replace("IconTheme=MintD-Glass", "IconTheme=Mint-Y-Blue"))
            Image.open(root_shot := files.parent.parent / "screenshot.png").resize((256, 160), Image.LANCZOS).save(root_shot.with_name("icon.png"))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
