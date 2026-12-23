#!/usr/bin/env python3
"""Quinas do menu de contexto GTK3. Rodar por meio de tools/nested.sh."""
import os, pathlib, subprocess, sys, tempfile, time
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
js = lambda code: subprocess.run([ROOT / "tools/nest-eval.sh", code], capture_output=True, text=True).stdout.strip()
app = subprocess.Popen([sys.executable, ROOT / "tests/menu_window.py"], stderr=subprocess.DEVNULL)
time.sleep(3.5)
shot = pathlib.Path(os.environ.get("SHOT_DIR") or tempfile.mkdtemp(dir=os.environ.get("XDG_RUNTIME_DIR"))) / "menu-gtk.png"
js(f'new imports.gi.Cinnamon.Screenshot().screenshot(false,"{shot}",false,()=>{{}});1')
time.sleep(1)
img = Image.open(shot).convert("RGB")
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
ok = all(i >= 4 for i in insets)
print(("ok  " if ok else "FALHA"), "quinas do menu GTK arredondadas", insets)
sys.exit(not ok)
