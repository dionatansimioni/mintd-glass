#!/usr/bin/env python3
"""Transforma as fotos de tools/showcase.sh nas imagens de docs/img e desenha os ícones.

    tools/build-site-images.py PASTA_DAS_FOTOS
"""
import pathlib, sys

from PIL import Image, ImageDraw, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/img"
SCENES = ["files", "menu", "calendar", "terminal", "apps", "settings", "maximized"]
CORNER = (1345, 680, 1545, 805)    # quina inferior direita do Nemo, em files.png


def save(image, name):
    image.save(OUT / f"{name}.webp", quality=86, method=6)


def icon(size):
    """Um painel de vidro sobre as ondas do papel de parede."""
    k = 4 * size
    art = Image.open(ROOT / "wallpapers/mintd-dark.jpg").convert("RGB").crop((2300, 900, 3300, 1900)).resize((k, k))
    box, radius = [int(k * v) for v in (0.2, 0.3, 0.8, 0.7)], int(k * 0.09)
    glass = Image.blend(art.filter(ImageFilter.GaussianBlur(k * 0.05)), Image.new("RGB", (k, k), "white"), 0.32)
    mask = Image.new("L", (k, k)); ImageDraw.Draw(mask).rounded_rectangle(box, radius, fill=255)
    art.paste(glass, (0, 0), mask)
    draw = ImageDraw.Draw(art)
    draw.rounded_rectangle(box, radius, outline=(255, 255, 255), width=max(2, k // 90))
    shape = Image.new("L", (k, k)); ImageDraw.Draw(shape).rounded_rectangle([0, 0, k - 1, k - 1], int(k * 0.22), fill=255)
    art = art.convert("RGBA"); art.putalpha(shape)
    return art.resize((size, size), Image.LANCZOS)


def main(shots):
    shots = pathlib.Path(shots)
    OUT.mkdir(parents=True, exist_ok=True)
    for side in ("before", "after"):
        for scene in SCENES:
            save(Image.open(shots / side / f"{scene}.png").convert("RGB"), f"{scene}-{side}")
        corner = Image.open(shots / side / "files.png").convert("RGB").crop(CORNER)
        save(corner.resize((1600, 1000), Image.NEAREST), f"corner-{side}")
        save(Image.open(shots / f"{side}-light/files.png").convert("RGB"), f"files-{side}-light")
    # Prévia para redes sociais: metade antes, metade depois.
    card = Image.open(shots / "after/files.png").convert("RGB")
    left = Image.open(shots / "before/files.png").convert("RGB")
    card.paste(left.crop((0, 0, 960, 1000)), (0, 0))
    ImageDraw.Draw(card).rectangle([958, 0, 961, 1000], fill="white")
    card.crop((0, 200, 1600, 1000)).resize((1280, 640), Image.LANCZOS).save(OUT / "social.png", optimize=True)
    icon(180).save(OUT / "icon.png")
    for mode in ("dark", "light"):
        save(Image.open(ROOT / f"wallpapers/mintd-{mode}.jpg").convert("RGB").resize((1920, 1080), Image.LANCZOS), f"wallpaper-{mode}")
    for folder in ("applet/mintd-menu@diolinux.com.br", "extension/mintd-glass@diolinux.com.br"):
        icon(128).save(ROOT / folder / "icon.png")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
