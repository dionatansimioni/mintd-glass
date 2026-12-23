"""Verificações da extensão, executadas DENTRO de tools/nested.sh.

Medem pixels da tela aninhada, e não só o estado interno dos objetos.
"""
import json, os, pathlib, re, subprocess, sys, time
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
UUID = "diolinux-glass@diolinux.com.br"
NEST = pathlib.Path(os.environ["NEST_DIR"])
FIND = 'global.get_window_actors().find(a=>a.meta_window.get_wm_class()=="square_window.py")'
EFFECT = 'diolinux-rounded-corners'
failures = []


def js(code):
    r = subprocess.run([ROOT / "tools/nest-eval.sh", code], capture_output=True, text=True, timeout=20)
    if r.returncode:
        raise RuntimeError(r.stdout + r.stderr)
    return r.stdout.strip()


def wait(code, seconds=8):
    end = time.time() + seconds
    while time.time() < end:
        if js(code) == "true":
            return True
        time.sleep(0.1)
    return False


def check(name, ok, detail=""):
    print(("ok   " if ok else "FALHA ") + name + (f"  [{detail}]" if detail else ""))
    if not ok:
        failures.append(name)


def shot(name):
    path = pathlib.Path(os.environ.get("SHOT_DIR", NEST)) / f"{name}.png"
    path.unlink(missing_ok=True)
    js(f'var done=false;new imports.gi.Cinnamon.Screenshot().screenshot(false,"{path}",false,()=>{{done=true}});1')
    wait("done")
    return Image.open(path).convert("RGB")


def is_red(p):
    return p[0] > 220 and p[1] < 90 and p[2] < 90


def corner_state(img, f):
    """Para cada canto: (pixel extremo ainda é da janela?, pixel após a curva é?)"""
    x, y, w, h = f
    pts = [(x, y, 1, 1), (x + w - 1, y, -1, 1), (x, y + h - 1, 1, -1), (x + w - 1, y + h - 1, -1, -1)]
    return [(is_red(img.getpixel((a + dx, b + dy))), is_red(img.getpixel((a + 14 * dx, b + 2 * dy)))) for a, b, dx, dy in pts]


app = subprocess.Popen([sys.executable, "-I", ROOT / "tests/square_window.py"])
try:
    check("extensão carregada", js("imports.ui.extensionSystem.runningExtensions.join()") == UUID)
    check("janela de teste mapeada", wait(f"!!({FIND})"))
    time.sleep(0.5)
    js(f"({FIND}).meta_window.move_frame(false,500,120);1")
    time.sleep(0.5)
    frame = json.loads(js(f"var f=({FIND}).meta_window.get_frame_rect();JSON.stringify([f.x,f.y,f.width,f.height])"))
    print("     efeito:", js(f"JSON.stringify(({FIND}).get_first_child().get_effect('{EFFECT}').last)"), "janela:", frame)
    state = corner_state(shot("cantos"), frame)
    check("quatro cantos recortados (raio 12)", all(not tip and inside for tip, inside in state), state)

    js(f"({FIND}).meta_window.move_resize_frame(false,520,140,500,360);1")
    time.sleep(0.6)
    frame = json.loads(js(f"var f=({FIND}).meta_window.get_frame_rect();JSON.stringify([f.x,f.y,f.width,f.height])"))
    state = corner_state(shot("cantos-redimensionada"), frame)
    check("cantos acompanham o redimensionamento", all(not t and i for t, i in state), state)

    js(f"({FIND}).meta_window.maximize(3);1")
    check("maximizada fica reta", wait(f"!({FIND}).get_first_child().get_effect('{EFFECT}')"))
    js(f"({FIND}).meta_window.unmaximize(3);1")
    check("restaurada volta a arredondar", wait(f"!!({FIND}).get_first_child().get_effect('{EFFECT}')"))

    js('var menu=imports.ui.main.uiGroup.get_children().find(a=>a.has_style_class_name&&a.has_style_class_name("appmenu-background"));menu._delegate.open(false);1')
    time.sleep(0.6)
    check("blur imediatamente abaixo do menu", js("var p=menu.get_previous_sibling();p.get_n_children()==1&&p.visible&&p.width==menu.width") == "true")
    shot("menu")

    # Vazamento: abrir e fechar não pode acumular atores.
    count = "imports.ui.main.uiGroup.get_n_children()"
    js("menu._delegate.close(false);1"); before = js(count)
    js("for(let i=0;i<30;i++){menu._delegate.open(false);menu._delegate.close(false)};1")
    check("abrir/fechar o menu 30x não acumula atores", js(count) == before, f"{before} -> {js(count)}")

    js("imports.gi.Gio.Settings.new('org.cinnamon').set_strv('enabled-extensions',[]);1")
    check("desativar remove a extensão", wait("imports.ui.extensionSystem.runningExtensions.length==0"))
    check("desativar remove os cantos", js(f"!({FIND}).get_first_child().get_effect('{EFFECT}')") == "true")
    left = js("imports.ui.main.uiGroup.get_children().filter(c=>c.get_effects().length).length")
    check("desativar remove os blurs", left == "0", left)

    log = pathlib.Path(os.environ["NEST_LOG"]).read_text(errors="replace")
    bad = [l for l in log.splitlines() if re.search(r"JS ERROR|LookingGlass/(error|trace)|compilation failed|Failed to link|already disposed", l)]
    check("log sem erros de JS ou de shader", not bad, " | ".join(bad[:3])[:400])
finally:
    app.terminate()
print(f"\n{len(failures)} falha(s)")
sys.exit(bool(failures))
