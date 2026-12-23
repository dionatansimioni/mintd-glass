"""Verificações da extensão, executadas DENTRO de tools/nested.sh.

Medem pixels da tela aninhada, e não só o estado interno dos objetos.
"""
import json, os, pathlib, re, subprocess, sys, time

from PIL import Image, ImageChops

ROOT = pathlib.Path(__file__).resolve().parent.parent
UUID = "diolinux-glass@diolinux.com.br"
NEST = pathlib.Path(os.environ["NEST_DIR"])
FIND = 'global.get_window_actors().find(a=>a.meta_window.get_wm_class()=="square_window.py")'
EFFECT = 'diolinux-rounded-corners'
GROUP = sys.argv[1] if len(sys.argv) > 1 else "tudo"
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


def corner_cut(img, f):
    """Pixels recortados em cada canto (12x12). Raio 12 tira ~31 dos 144."""
    x, y, w, h = f
    corners = [(x, y, 1, 1), (x + w - 1, y, -1, 1), (x, y + h - 1, 1, -1), (x + w - 1, y + h - 1, -1, -1)]
    return [sum(img.getpixel((a + i * dx, b + j * dy))[0] < 200 for i in range(12) for j in range(12)) for a, b, dx, dy in corners]


def good_cut(cuts):
    return all(22 <= c <= 40 for c in cuts) and max(cuts) - min(cuts) <= 4


app = subprocess.Popen([sys.executable, "-I", ROOT / "tests/square_window.py"])
try:
    check("extensão carregada", js("imports.ui.extensionSystem.runningExtensions.join()") == UUID)
    check("janela de teste mapeada", wait(f"!!({FIND})"))
    time.sleep(0.5)
    js(f"({FIND}).meta_window.move_frame(false,500,120);1")
    time.sleep(0.5)
    if GROUP in ("tudo", "janelas"):
        frame = json.loads(js(f"var f=({FIND}).meta_window.get_frame_rect();JSON.stringify([f.x,f.y,f.width,f.height])"))
        print("     efeito:", js(f"JSON.stringify(({FIND}).get_first_child().get_effect('{EFFECT}').last)"), "janela:", frame)
        state = corner_cut(shot("cantos"), frame)
        check("quatro cantos recortados (raio 12)", good_cut(state), state)

        js(f"({FIND}).meta_window.move_resize_frame(false,520,140,500,360);1")
        time.sleep(0.6)
        frame = json.loads(js(f"var f=({FIND}).meta_window.get_frame_rect();JSON.stringify([f.x,f.y,f.width,f.height])"))
        state = corner_cut(shot("cantos-redimensionada"), frame)
        check("cantos acompanham o redimensionamento", good_cut(state), state)

        x11 = subprocess.Popen([sys.executable, "-I", ROOT / "tests/square_window.py"], env=dict(os.environ, GDK_BACKEND="x11"))
        old = 'global.get_window_actors().find(a=>a.meta_window.get_client_type()==1&&/square/i.test(a.meta_window.get_wm_class()))'
        check("janela X11 mapeada na sessão isolada", wait(f"!!({old})"))
        js(f"({old}).meta_window.move_frame(false,60,120);({old}).meta_window.activate(0);1")
        time.sleep(0.6)
        frame = json.loads(js(f"var f=({old}).meta_window.get_frame_rect();JSON.stringify([f.x,f.y,f.width,f.height])"))
        state = corner_cut(shot("cantos-x11"), frame)
        check("quatro cantos recortados em app X11", good_cut(state), f"{state} {frame}")
        x11.terminate()

        js(f"({FIND}).meta_window.maximize(3);1")
        check("maximizada fica reta", wait(f"!({FIND}).get_first_child().get_effect('{EFFECT}')"))
        js(f"({FIND}).meta_window.unmaximize(3);1")
        check("restaurada volta a arredondar", wait(f"!!({FIND}).get_first_child().get_effect('{EFFECT}')"))

    nemo = 'global.get_window_actors().find(a=>a.meta_window.get_wm_class()=="nemo")'
    files = subprocess.Popen(["nemo", "--no-desktop", "/usr/share"], stderr=subprocess.DEVNULL)
    check("Nemo mapeado", wait(f"!!({nemo})"))
    js(f"({nemo}).meta_window.move_resize_frame(false,60,60,820,560);1")
    time.sleep(1)
    check("Nemo tem blur abaixo da superfície", js(f"var k=({nemo}).get_children();k.length==2&&k[1].toString().includes('MetaSurfaceActor')") == "true")
    check("janela opaca não recebe blur", js(f"({FIND}).get_n_children()==1") == "true")
    # O efeito de cantos não pode mudar a cor de uma janela translúcida.
    fx = f"({nemo}).get_children()[1]"
    a = shot("nemo").getpixel((80, 480))
    js(f"var e={fx}.get_effect('{EFFECT}');e.enabled=false;1")
    time.sleep(0.3)
    b = shot("nemo-sem-efeito").getpixel((80, 480))
    js("e.enabled=true;1")
    check("cantos preservam a cor do vidro", max(abs(x - y) for x, y in zip(a, b)) <= 3, f"{a} x {b}")

    if GROUP in ("tudo", "menu"):
        js('var menu=imports.ui.main.uiGroup.get_children().find(a=>a.has_style_class_name&&a.has_style_class_name("diolinux-menu"));menu._delegate.open(false);1')
        time.sleep(0.6)
        check("blur imediatamente abaixo do menu", js("var p=menu.get_previous_sibling();p.get_n_children()==1&&p.visible&&p.width==menu.width") == "true")
        shot("menu")
        # Sem o conteúdo do menu sobra só fundo + blur: não pode haver borda nítida,
        # nem com uma janela translúcida (Nemo) atrás.
        js("menu.get_child().opacity=0;1")
        time.sleep(0.4)
        x, y, w, h = json.loads(js("JSON.stringify([menu.x,menu.y,menu.width,menu.height])"))
        px = shot("menu-vazio").convert("L").crop((int(x) + 20, int(y) + 20, int(x + w) - 20, int(y + h) - 20))
        sharp = ImageChops.difference(px, ImageChops.offset(px, 1, 0)).crop((1, 0, px.width, px.height)).getextrema()[1]
        check("nada nítido atrás do menu", sharp <= 8, f"maior salto entre pixels vizinhos: {sharp}")
        js("menu.get_child().opacity=255;1")

        # Vazamento: abrir e fechar não pode acumular atores.
        count = "imports.ui.main.uiGroup.get_n_children()"
        js('var ap=menu._delegate.launcher;ap._entry.set_text("calcul");1')
        time.sleep(0.2)
        found = js("ap._visibleRows().map(r=>r.app.get_id()).join()")
        check("busca encontra e seleciona a Calculadora", "Calculator" in found and "Calculator" in js("ap._selected.app.get_id()"), found)
        js("menu._delegate.close(false);1"); before = js(count)
        js("for(let i=0;i<30;i++){menu._delegate.open(false);menu._delegate.close(false)};1")
        check("abrir/fechar o menu 30x não acumula atores", js(count) == before, f"{before} -> {js(count)}")

    js("imports.gi.Gio.Settings.new('org.cinnamon').set_strv('enabled-extensions',[]);1")
    check("desativar remove a extensão", wait("imports.ui.extensionSystem.runningExtensions.length==0"))
    check("desativar remove os cantos", js(f"!({FIND}).get_first_child().get_effect('{EFFECT}')") == "true")
    left = js("imports.ui.main.uiGroup.get_children().filter(c=>c.get_effects().length).length")
    check("desativar remove os blurs", left == "0", left)

    check("desativar remove o blur do Nemo", js(f"({nemo}).get_n_children()") == "1")

    log = pathlib.Path(os.environ["NEST_LOG"]).read_text(errors="replace")
    bad = [l for l in log.splitlines() if re.search(r"JS ERROR|LookingGlass/(error|trace)|compilation failed|Failed to link|already disposed", l)]
    check("log sem erros de JS ou de shader", not bad, " | ".join(bad[:3])[:400])
finally:
    app.terminate()
    subprocess.run(["nemo", "-q"], stderr=subprocess.DEVNULL)
print(f"\n{len(failures)} falha(s)")
sys.exit(bool(failures))
