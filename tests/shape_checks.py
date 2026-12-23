#!/usr/bin/env python3
"""Miniaturas e janelas seguem as opções de cantos. Rodar por meio de tools/nested.sh."""
import pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
from bench import GLASS, ROUNDED, check, finish, js, option, python, shot, surface, wait, window

FIND = window("square_window.py")
app = python("square_window.py")
try:
    check("janela de teste mapeada", wait(f"!!({FIND})"))
    time.sleep(0.5)
    # A mesma cópia que o Alt+Tab faz, no recipiente com o nome que ele usa.
    js(f"var f=({FIND}).meta_window.get_frame_rect();"
       "var popup=new imports.gi.St.Widget({name:'altTabPopup',x:40,y:40,width:200,height:200});"
       f"popup.add_child(imports.misc.windowUtils.createWindowClone(({FIND}).meta_window,200,200,false,false)[0].actor);"
       "imports.ui.main.uiGroup.add_actor(popup);1")
    time.sleep(0.5)
    thumb = "(function find(a){return a.get_effect('diolinux-thumbnail')||a.get_children().map(find).find(e=>e)||null})(popup)"
    radius = lambda effect: js(f"var e={effect};e&&e.enabled&&e.last?Math.round(e.last.radius*10)/10:'reta'")
    main = f"{surface(FIND)}.get_effect('{ROUNDED}')"
    ratio = float(js(f"{thumb}.last.width/({FIND}).meta_window.get_buffer_rect().width"))
    for value in (12, 24, 4):
        option(GLASS, "corner-radius", value)
        time.sleep(0.3)
        expected = max(min(7, value), value * ratio)
        got = radius(thumb)
        check(f"raio {value}: janela", radius(main) == str(value), radius(main))
        check(f"raio {value}: miniatura", got != "reta" and abs(float(got) - expected) <= 0.1, f"{got}, esperado {expected:.1f}")
        shot(f"miniatura-{value}")
    option(GLASS, "corners-enabled", False)
    time.sleep(0.3)
    check("cantos desligados: janela reta", radius(main) == "reta", radius(main))
    check("cantos desligados: miniatura reta", radius(thumb) == "reta", radius(thumb))
    option(GLASS, "corners-enabled", True)
    time.sleep(0.3)
    check("cantos religados", "reta" not in (radius(main), radius(thumb)), (radius(main), radius(thumb)))
finally:
    app.terminate()
finish()
