#!/usr/bin/env python3
"""Abre apps um a um na sessão isolada e captura cada janela, para revisão visual.

Uso: tools/nested.sh python3 tools/audit.py PASTA nome=comando [nome=comando...]
Só abre as telas; não clica em nada. Imprime a distância do botão fechar até a
borda direita e o topo da janela, em pixels lógicos.
"""
import json, os, pathlib, signal, subprocess, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
from bench import ROOT, data, js, scale, shot, stage

out = pathlib.Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)
ACCENTS = [bytes.fromhex(p["accent"][1:]) for p in json.loads((ROOT / "theme/palette.json").read_text()).values()]
LIST = ("global.get_window_actors().filter(a=>a.meta_window&&[0,3,4].includes(a.meta_window.get_window_type())&&"
        "a.meta_window.get_title()!==null).map(a=>{let f=a.meta_window.get_frame_rect();"
        "return [a.meta_window.get_stable_sequence(),f.x,f.y,f.width,f.height,a.meta_window.get_title(),a.meta_window.get_client_type()]})")


def windows():
    return data(LIST)


def close_button(img, k, w, h):
    """Centro do botão fechar da janela em foco (círculo na cor de destaque)."""
    x0, y0 = max(0, round((w - 60) * k)), 0
    hits = [(x, y) for x in range(x0, min(img.width, round(w * k))) for y in range(y0, min(img.height, round(50 * k)))
            if any(all(abs(a - b) < 14 for a, b in zip(img.getpixel((x, y)), accent)) for accent in ACCENTS)]
    if len(hits) < 40:
        return None
    xs, ys = [p[0] for p in hits], [p[1] for p in hits]
    return round(w - (min(xs) + max(xs) + 1) / 2 / k, 1), round((min(ys) + max(ys) + 1) / 2 / k, 1)


WIDTH, HEIGHT = stage()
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
           f"let f=w.get_frame_rect();w.move_frame(false,Math.max(40,Math.round(({WIDTH}-f.width)/2)),40);w.activate(0);1")
        time.sleep(0.5)
        found = [w for w in windows() if w[0] == seq]
        _, x, y, w, h, title, kind = found[0] if found else new[-1]
        path = out / f"{name}.png"
        img = shot(name)
        k = scale(img)
        frame = img.crop([round(v * k) for v in (x, y, x + w, y + h)])
        img.crop([round(v * k) for v in (max(0, x - 36), max(0, y - 36), min(WIDTH, x + w + 36), min(HEIGHT, y + h + 36))]).save(path)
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
