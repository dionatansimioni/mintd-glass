#!/usr/bin/env python3
"""O blur das janelas mostra o que está atrás, ao vivo. Rodar por meio de tools/nested.sh."""
import pathlib, subprocess, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
from bench import NEST, check, finish, js, launch, python, scale, shot, window


def glass(name):
    """Cor do vidro na barra lateral do Nemo: dois pontos, um alto e um baixo."""
    img = shot(f"vivo-{name}")
    k = scale(img)
    return [img.getpixel((round(x * k), round(y * k))) for x, y in ((105, 400), (105, 520))]


def redness(p):
    return p[0] - (p[1] + p[2]) / 2


RED, NEMO = window("live_window.py"), window("nemo")
flag = NEST / "azul"
# Ponteiro no canto: sobre a janela, acenderia a linha que é medida.
js("var CL=imports.gi.Clutter,vp=CL.get_default_backend().get_default_seat().create_virtual_device(CL.InputDeviceType.POINTER_DEVICE);"
   "vp.notify_absolute_motion(global.get_current_time()*1000,-5000,-5000);1")
red = python("live_window.py", flag)
time.sleep(1.5)
nemo = launch("nemo", "--no-desktop", "/usr/share")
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
    # Maximizada, a borda da janela de trás não pode aparecer nítida no vidro.
    js(f"({NEMO}).meta_window.maximize(3);({RED}).meta_window.move_resize_frame(false,0,330,400,240);1")
    time.sleep(1)
    img = shot("vivo-maximizada")
    k = scale(img)
    column = [img.getpixel((round(4 * k), y)) for y in range(round(200 * k), round(640 * k))]
    jump = max(max(abs(a - b) for a, b in zip(p, q)) for p, q in zip(column, column[1:]))
    check("blur completo em janela maximizada", jump <= 8 and max(map(redness, column)) > 20, f"maior salto {jump}")
    js(f"({NEMO}).meta_window.unmaximize(3);({NEMO}).meta_window.move_resize_frame(false,60,60,700,560);1")
    time.sleep(1)
    red.terminate()
    time.sleep(1)
    closed = glass("fechada")
    check("fechar a janela de trás limpa o vidro", max(abs(a - b) for a, b in zip(closed[0], base[0])) <= 4, f"{closed[0]} x {base[0]}")
finally:
    red.terminate()
    subprocess.run(["nemo", "-q"], stderr=subprocess.DEVNULL)
finish()
