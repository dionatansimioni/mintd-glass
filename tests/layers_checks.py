#!/usr/bin/env python3
"""O blur fica atrás do conteúdo quando o app cria e remove superfícies.
Rodar por meio de tools/nested.sh."""
import pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
from bench import check, data, finish, frame, js, python, scale, shot, wait, window

FIND = window("layers_window.py")
app = python("layers_window.py")
try:
    check("janela de teste mapeada", wait(f"!!({FIND})"))
    time.sleep(0.5)
    # Confere a ordem em cada quadro desenhado: nem um deles pode sair errado.
    js(f"""var seen={{frames:0,wrong:0,most:0}},target={FIND};
        var paintId=global.stage.connect('after-paint',()=>{{
            let names=target.get_children().map(c=>c.name);
            seen.frames++; seen.most=Math.max(seen.most,names.length);
            if(names.indexOf('diolinux-blur')!==0)seen.wrong++;}});1""")
    time.sleep(5)
    js("global.stage.disconnect(paintId);1")
    seen = data("seen")
    check("o app criou superfícies durante o teste", seen["most"] >= 3, seen)
    check("blur atrás do conteúdo em todos os quadros", seen["frames"] > 5 and seen["wrong"] == 0, seen)
    x, y, w, h = frame(FIND)
    img = shot("camadas")
    k = scale(img)
    pixel = img.getpixel((int((x + 30) * k), int((y + h - 30) * k)))
    check("o conteúdo aparece", pixel[0] > 180 and max(pixel[1:]) < 60, pixel)
finally:
    app.terminate()
check("janela fechada", wait(f"!({FIND})"))
time.sleep(0.5)
finish()
