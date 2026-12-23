#!/usr/bin/env python3
"""Desenha os wallpapers (claro e escuro) com o degradê da marca Diolinux, em
tons mais brandos que os do logo.

Arte original em SVG, rasterizada em 4K. Só precisa ser executado quando a arte
mudar; os JPG resultantes ficam versionados em wallpapers/.
"""
import io, pathlib
import gi
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf
from PIL import Image, ImageChops

W, H = 3840, 2160
OUT = pathlib.Path(__file__).resolve().parent.parent / "wallpapers"
MODES = {"dark": dict(bg="#0b0d13", bg2="#141a2b", o=(.95, .80, .62), ring=".16"),
         "light": dict(bg="#f3f5fb", bg2="#dfe8fb", o=(.62, .52, .42), ring=".55")}


def svg(m):
    ribbon = lambda y, a, o, g: (f'<path d="M-200 {y} C 700 {y - a}, 1500 {y + a}, 2300 {y - a * .35} S 3500 {y - a * 1.5}, 4100 {y - a * .6} '
                                 f'L4100 2400 L-200 2400Z" fill="url(#{g})" fill-opacity="{o}"/>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}"><defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{m['bg2']}"/><stop offset="1" stop-color="{m['bg']}"/></linearGradient>
<linearGradient id="a" x1="0" y1="0" x2="1" y2=".25"><stop offset="0" stop-color="#4a9fe0"/><stop offset=".55" stop-color="#3a6fb5"/><stop offset="1" stop-color="#b368c9"/></linearGradient>
<linearGradient id="b" x1="0" y1="0" x2="1" y2=".2"><stop offset="0" stop-color="#3a6fb5"/><stop offset=".6" stop-color="#6a5bb8"/><stop offset="1" stop-color="#b368c9"/></linearGradient>
<linearGradient id="c" x1="0" y1="0" x2="1" y2=".2"><stop offset="0" stop-color="#4a9fe0"/><stop offset="1" stop-color="#3f7cc4"/></linearGradient>
<radialGradient id="g"><stop offset="0" stop-color="#3f7cc4" stop-opacity=".55"/><stop offset="1" stop-color="#3f7cc4" stop-opacity="0"/></radialGradient>
</defs><rect width="{W}" height="{H}" fill="url(#bg)"/>
<ellipse cx="2900" cy="700" rx="1500" ry="1100" fill="url(#g)"/>
<g fill="none" stroke="url(#a)" stroke-opacity="{m['ring']}"><circle cx="2870" cy="800" r="520" stroke-width="3"/><circle cx="2870" cy="800" r="700" stroke-width="2"/><circle cx="2870" cy="800" r="900" stroke-width="1.5"/></g>
{ribbon(1480, 300, m['o'][2], 'b')}{ribbon(1690, 260, m['o'][1], 'a')}{ribbon(1910, 200, m['o'][0], 'c')}</svg>'''


for name, mode in MODES.items():
    loader = GdkPixbuf.PixbufLoader.new_with_type("svg")
    loader.write(svg(mode).encode())
    loader.close()
    ok, data = loader.get_pixbuf().save_to_bufferv("png", [], [])
    img = Image.open(io.BytesIO(data)).convert("RGB")
    # ruído leve: evita faixas visíveis nos degradês
    noise = Image.merge("RGB", [Image.effect_noise((W, H), 5)] * 3)
    img = ImageChops.add(img, noise, scale=1, offset=-128)
    img.save(OUT / f"diolinux-{name}.jpg", quality=92)
    print(OUT / f"diolinux-{name}.jpg")
