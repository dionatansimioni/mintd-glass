#!/usr/bin/env python3
"""O blur das janelas mostra o que está atrás, ao vivo. Rodar por meio de tools/nested.sh."""
import os, pathlib, re, subprocess, sys, time
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(os.environ.get("SHOT_DIR") or os.environ["NEST_DIR"])
bad = 0


def js(code):
    return subprocess.run([ROOT / "tools/nest-eval.sh", code], capture_output=True, text=True, timeout=20).stdout.strip()


def check(name, ok, detail=""):
    global bad
    bad += not ok
    print("ok  " if ok else "FALHA", name, detail)


def shot(name):
    path = OUT / f"vivo-{name}.png"
    js(f'new imports.gi.Cinnamon.Screenshot().screenshot(false,"{path}",false,()=>{{}});1')
    time.sleep(0.7)
    return Image.open(path).convert("RGB")


def glass(name):
    """Cor do vidro na barra lateral do Nemo: dois pontos, um alto e um baixo."""
    img = shot(name)
    k = img.width / width
    return [img.getpixel((round(x * k), round(y * k))) for x, y in ((105, 400), (105, 520))]


def redness(p):
    return p[0] - (p[1] + p[2]) / 2


WIN = lambda c: f'global.get_window_actors().find(a=>a.meta_window.get_wm_class()=="{c}")'
RED, NEMO = WIN("live_window.py"), WIN("nemo")
flag = pathlib.Path(os.environ["NEST_DIR"]) / "azul"
width = int(js("global.stage.width"))
red = subprocess.Popen([sys.executable, ROOT / "tests/live_window.py", flag], stderr=subprocess.DEVNULL)
time.sleep(1.5)
nemo = subprocess.Popen(["nemo", "--no-desktop", "/usr/share"], stderr=subprocess.DEVNULL)
time.sleep(2.5)
try:
    js(f"({NEMO}).meta_window.move_resize_frame(false,60,60,700,560);({RED}).meta_window.move_resize_frame(false,900,60,300,400);1")
    time.sleep(0.6)
    base = glass("longe")
    # Só a janela vermelha se move; a do Nemo não recebe nenhum evento.
    js(f"({RED}).meta_window.move_resize_frame(false,40,330,400,240);1")
    time.sleep(0.6)
    behind = glass("atras")
    check("vidro reflete a janela de trás", redness(behind[0]) > redness(base[0]) + 30, f"{base[0]} -> {behind[0]}")
    flag.touch()
    time.sleep(0.8)
    blue = glass("conteudo")
    check("vidro acompanha a mudança de conteúdo", blue[0][2] > behind[0][2] + 30 and redness(blue[0]) < redness(behind[0]) - 30,
          f"{behind[0]} -> {blue[0]}")
    flag.unlink()
    js(f"({RED}).meta_window.minimize();1")
    time.sleep(1)
    gone = glass("minimizada")
    check("minimizar limpa o vidro", max(abs(a - b) for a, b in zip(gone[0], base[0])) <= 4, f"{gone[0]} x {base[0]}")
    js(f"({RED}).meta_window.unminimize();({RED}).meta_window.activate(0);1")
    time.sleep(1)
    # quem está em cima não pode aparecer no vidro de quem está embaixo
    js(f"({RED}).meta_window.move_resize_frame(false,300,330,300,240);1")
    time.sleep(0.6)
    above = glass("acima")
    check("janela acima não entra no vidro", redness(above[0]) < redness(base[0]) + 15, f"{above[0]} x {base[0]}")
    js(f"({NEMO}).meta_window.raise();({RED}).meta_window.move_resize_frame(false,40,330,400,240);1")
    time.sleep(0.6)
    again = glass("reempilhada")
    check("vidro segue a nova ordem das janelas", redness(again[0]) > redness(base[0]) + 30, again[0])
    red.terminate()
    time.sleep(1)
    closed = glass("fechada")
    check("fechar a janela de trás limpa o vidro", max(abs(a - b) for a, b in zip(closed[0], base[0])) <= 4, f"{closed[0]} x {base[0]}")
    log = pathlib.Path(os.environ["NEST_LOG"]).read_text(errors="replace")
    errors = [l for l in log.splitlines() if re.search(r"JS ERROR|LookingGlass/(error|trace)|CRITICAL|already disposed", l)]
    check("log sem erros", not errors, " | ".join(errors[:3])[:500])
finally:
    red.terminate()
    subprocess.run(["nemo", "-q"], stderr=subprocess.DEVNULL)
sys.exit(bool(bad))
