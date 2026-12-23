#!/usr/bin/env python3
"""Abre apps um a um na sessão isolada e captura cada janela, para revisão visual.

Uso: tools/nested.sh python3 tools/audit.py PASTA nome=comando [nome=comando...]
Só abre as telas; não clica em nada. Imprime a distância do botão fechar até a
borda direita e o topo da janela, em pixels lógicos.
"""
import json, os, pathlib, signal, subprocess, sys, time
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
out = pathlib.Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)
ACCENT = (0x2b, 0x78, 0xc9)
LIST = ("JSON.stringify(global.get_window_actors().filter(a=>a.meta_window&&[0,3,4].includes(a.meta_window.get_window_type())&&"
        "a.meta_window.get_title()!==null).map(a=>{let f=a.meta_window.get_frame_rect();"
        "return [a.meta_window.get_stable_sequence(),f.x,f.y,f.width,f.height,a.meta_window.get_title(),a.meta_window.get_client_type()]}))")


def js(code):
    return subprocess.run([ROOT / "tools/nest-eval.sh", code], capture_output=True, text=True, timeout=20).stdout.strip()


def windows():
    try:
        return json.loads(js(LIST))
    except ValueError:
        return []


def close_button(img, k, w, h):
    """Centro do botão fechar da janela em foco (círculo na cor de destaque)."""
    x0, y0 = max(0, round((w - 60) * k)), 0
    hits = [(x, y) for x in range(x0, min(img.width, round(w * k))) for y in range(y0, min(img.height, round(50 * k)))
            if all(abs(a - b) < 14 for a, b in zip(img.getpixel((x, y)), ACCENT))]
    if len(hits) < 40:
        return None
    xs, ys = [p[0] for p in hits], [p[1] for p in hits]
    return round(w - (min(xs) + max(xs) + 1) / 2 / k, 1), round((min(ys) + max(ys) + 1) / 2 / k, 1)


stage = [int(v) for v in js("global.stage.width+' '+global.stage.height").split()]
for item in sys.argv[2:]:
    name, command = item.split("=", 1)
    before = {w[0] for w in windows()}
    log = open(out / f"{name}.log", "w")
    app = subprocess.Popen(command, shell=True, start_new_session=True, stdout=log, stderr=log)
    new, end = [], time.time() + 12
    while time.time() < end and not new:
        time.sleep(0.3)
        new = [w for w in windows() if w[0] not in before]
    if new:
        time.sleep(float(os.environ.get("AUDIT_WAIT", "1.8")))
        new = [w for w in windows() if w[0] not in before] or new
        seq, *_ = new[-1]
        js(f"var w=global.get_window_actors().map(a=>a.meta_window).find(w=>w.get_stable_sequence()=={seq});"
           f"let f=w.get_frame_rect();w.move_frame(false,Math.max(40,Math.round(({stage[0]}-f.width)/2)),40);w.activate(0);1")
        time.sleep(0.5)
        found = [w for w in windows() if w[0] == seq]
        _, x, y, w, h, title, kind = found[0] if found else new[-1]
        path = out / f"{name}.png"
        js(f'new imports.gi.Cinnamon.Screenshot().screenshot(false,"{path}",false,()=>{{}});1')
        time.sleep(0.7)
        img = Image.open(path).convert("RGB")
        k = img.width / stage[0]
        frame = img.crop([round(v * k) for v in (x, y, x + w, y + h)])
        img.crop([round(v * k) for v in (max(0, x - 36), max(0, y - 36), min(stage[0], x + w + 36), min(stage[1], y + h + 36))]).save(path)
        print(f"{name:22} {w}x{h} {'X11' if kind else 'wl '} fechar={close_button(frame, k, w, h)} {title!r}", flush=True)
    else:
        print(f"{name:22} SEM JANELA", flush=True)
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(app.pid, sig)
        except ProcessLookupError:
            break
        time.sleep(0.4)
    js("global.get_window_actors().map(a=>a.meta_window).filter(w=>[0,3,4].includes(w.get_window_type())).forEach(w=>w.delete(global.get_current_time()));1")
    time.sleep(0.3)
