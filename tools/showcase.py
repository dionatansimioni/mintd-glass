#!/usr/bin/env python3
"""Fotografa as cenas do comparativo do site. Rodar por meio de tools/showcase.sh.

As janelas ficam nos mesmos lugares nos dois visuais; só muda o tema.
"""
import os, pathlib, subprocess, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from bench import MENU, js, launch, shot, take_turn, wait, window

HOME = pathlib.Path.home()
STOCK_MENU = "menu@cinnamon.org"


def place(app, wm_class, x, y, w, h):
    """Abre um programa e deixa a janela visível no retângulo pedido."""
    process = launch(*app, cwd=HOME, stdout=subprocess.DEVNULL)
    find = window(wm_class)
    if not wait(f"!!({find})", 15):
        sys.exit(f"{wm_class} não abriu; janelas: " + js("global.get_window_actors().map(a=>a.meta_window.get_wm_class()).join()"))
    time.sleep(1.2)
    js(f"({find}).meta_window.move_resize_frame(false,{x},{y},{w},{h});({find}).meta_window.activate(global.get_current_time());1")
    time.sleep(0.6)
    return find, process


def close(find):
    js(f"({find}).meta_window.delete(global.get_current_time());1")
    wait(f"!({find})", 5)
    time.sleep(0.4)


def applet(uuid):
    return f"imports.ui.main.AppletManager.getRunningInstancesForUuid('{uuid}')[0]"


def with_menu(uuid, name):
    take_turn()
    js(f"{applet(uuid)}.menu.open(false);1")
    time.sleep(0.9)
    shot(name)
    js(f"{applet(uuid)}.menu.close(false);1")
    time.sleep(0.4)


subprocess.run(["xdg-user-dirs-update"])
for name in ("Projetos", "Fotos da viagem", "Música nova"):
    (HOME / name).mkdir(exist_ok=True)
(HOME / "Leia-me.txt").write_text("MintD Glass\n\nVidro de verdade no Cinnamon.\n")
for section in ("devices-expanded", "network-expanded"):
    subprocess.run(["gsettings", "set", "org.nemo.window-state", section, "false"])

nemo, _ = place(["nemo", "--no-desktop", HOME], "nemo", 420, 150, 1080, 640)
shot("files")
if os.environ.get("SCENES") != "desktop":
    menu = STOCK_MENU if js(f"!!{applet(STOCK_MENU)}") == "true" else MENU
    with_menu(menu, "menu")
    with_menu("calendar@cinnamon.org", "calendar")
    term, _ = place(["velocitty"], "org.x.velocitty", 200, 400, 860, 480)
    shot("terminal")
    close(term)
    calc, _ = place(["gnome-calculator"], "org.gnome.Calculator", 240, 290, 420, 580)
    shot("apps")
    close(calc)
    js(f"({nemo}).meta_window.maximize(3);1")
    time.sleep(1.2)
    shot("maximized")
    js(f"({nemo}).meta_window.unmaximize(3);1")
    time.sleep(0.8)
    place(["cinnamon-settings"], "cinnamon-settings.py", 250, 70, 960, 800)
    shot("settings")
subprocess.run(["nemo", "-q"])
