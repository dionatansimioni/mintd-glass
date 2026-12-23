#!/usr/bin/env python3
"""Quinas do menu de contexto GTK3. Rodar por meio de tools/nested.sh."""
import pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
from bench import check, finish, python, shot

app = python("menu_window.py")
time.sleep(3.5)
img = shot("menu-gtk")
app.terminate()

green = lambda p: p[1] > 105 and p[1] > 1.6 * max(p[0], p[2])    # sombra: 130+; vidro do menu: ~73
xs = [x for x in range(img.width) if img.getpixel((x, img.height // 4))[1] > 200 > img.getpixel((x, img.height // 4))[0]]
if not xs:
    sys.exit("FALHA janela de teste não apareceu")
# O menu é o que não é verde dentro da janela verde; mede linha a linha.
cx = (xs[0] + xs[-1]) // 2
rows = {}
for y in range(img.height):
    line = [x for x in range(xs[0] + 20, xs[-1] - 20) if not green(img.getpixel((x, y)))]
    if line and green(img.getpixel((xs[0] + 20, y))):
        rows[y] = (line[0], line[-1])
if len(rows) < 60:
    sys.exit(f"FALHA menu não apareceu [{len(rows)} linhas]")
top, bottom = min(rows), max(rows)
left, right = min(r[0] for r in rows.values()), max(r[1] for r in rows.values())
insets = [rows[top][0] - left, right - rows[top][1], rows[bottom][0] - left, right - rows[bottom][1]]
check("quinas do menu GTK arredondadas", all(i >= 4 for i in insets), insets)
finish()
