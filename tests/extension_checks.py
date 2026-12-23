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
    """Fração recortada em cada canto, em 12x12 px lógicos. Raio 12 tira ~21%."""
    k = img.width / STAGE_WIDTH    # a captura tem mais pixels em telas com escala
    x, y, w, h = [round(v * k) for v in f]
    n = round(12 * k)
    corners = [(x, y, 1, 1), (x + w - 1, y, -1, 1), (x, y + h - 1, 1, -1), (x + w - 1, y + h - 1, -1, -1)]
    return [round(100 * sum(img.getpixel((a + i * dx, b + j * dy))[0] < 200 for i in range(n) for j in range(n)) / n ** 2)
            for a, b, dx, dy in corners]


def good_cut(cuts):
    return all(15 <= c <= 30 for c in cuts) and max(cuts) - min(cuts) <= 4


STAGE_WIDTH = int(js("global.stage.width"))

app = subprocess.Popen([sys.executable, "-I", ROOT / "tests/square_window.py"])
try:
    check("extensão carregada", js("imports.ui.extensionSystem.runningExtensions.join()") == UUID)
    check("janela de teste mapeada", wait(f"!!({FIND})"))
    time.sleep(0.5)
    js(f"({FIND}).meta_window.move_resize_frame(false,500,120,400,348);1")    # múltiplos de 4: exatos em 125%
    time.sleep(0.5)
    if GROUP in ("tudo", "janelas"):
        frame = json.loads(js(f"var f=({FIND}).meta_window.get_frame_rect();JSON.stringify([f.x,f.y,f.width,f.height])"))
        print("     efeito:", js(f"JSON.stringify(({FIND}).get_children().find(c=>c.toString().includes('MetaSurfaceActor')).get_effect('{EFFECT}').last)"), "janela:", frame)
        state = corner_cut(shot("cantos"), frame)
        check("quatro cantos recortados (raio 12)", good_cut(state), state)

        img = shot("cantos")
        k = img.width / STAGE_WIDTH
        green = [img.getpixel((round((frame[0] + dx) * k), round((frame[1] + dy) * k))) for dx, dy in ((-0.5, -0.5), (frame[2] + 0.2, frame[3] + 0.2))]
        check("contorno de quina reta removido", all(g[1] < 200 or g[1] - g[0] < 100 for g in green), green)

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

        # Na quina da barra flutuante só pode haver wallpaper, sem resto de canto reto.
        panel = "imports.ui.main.getPanels().find(p=>p)"
        img = shot("painel")
        k = img.width / STAGE_WIDTH
        px, py, pw, ph = json.loads(js(f"JSON.stringify([{panel}.x,{panel}.y,{panel}.get_width(),{panel}.get_height()])"))
        at = lambda dx, dy: img.getpixel((round((px + dx) * k), round((py + dy) * k)))
        for name, inside, outside in (("superior esquerda", (9.5, 9.5), (6, 6)), ("inferior esquerda", (9.5, ph - 10.5), (6, ph - 6)),
                                      ("superior direita", (pw - 10.5, 9.5), (pw - 6, 6)), ("inferior direita", (pw - 10.5, ph - 10.5), (pw - 6, ph - 6))):
            diff = max(abs(a - b) for a, b in zip(at(*inside), at(*outside)))
            check(f"quina {name} do painel limpa", diff <= 24, f"{at(*inside)} x {at(*outside)}")

        docked = f"{panel}.has_style_class_name('diolinux-docked')"
        check("painel flutua sem janela maximizada", js(docked) == "false")
        bar = "imports.ui.main.uiGroup.get_children().find(a=>a.has_style_class_name&&a.has_style_class_name('diolinux-panel-bar'))"
        geometry = lambda: json.loads(js(f"var b={bar};JSON.stringify([b.x,b.y,b.width,b.height])"))
        floating, stage_h = geometry(), int(js("global.stage.height"))
        check("barra flutua a 8px das bordas", floating[0] == 8 and stage_h - floating[1] - floating[3] == 8, floating)
        js(f"var steps=[];{bar}.connect('notify::allocation',a=>steps.push(a.x));({FIND}).meta_window.maximize(3);1")
        check("painel encosta com janela maximizada", wait(docked))
        time.sleep(0.6)
        flat = geometry()
        check("barra encostada tem a mesma altura e vai de ponta a ponta",
              flat == [0, stage_h - floating[3], STAGE_WIDTH, floating[3]], f"{floating} -> {flat}")
        moves = int(js("new Set(steps.filter(x=>x>0&&x<8)).size"))
        check("transição da barra é animada", moves >= 3, f"{moves} posições intermediárias")
        bottom = int(js(f"var f=({FIND}).meta_window.get_frame_rect();f.y+f.height"))
        check("janela maximizada termina onde a barra começa", bottom == flat[1], f"{bottom} x {flat[1]}")
        shot("encostado")
        check("maximizada fica reta", wait(f"!({FIND}).get_children().find(c=>c.toString().includes('MetaSurfaceActor')).get_effect('{EFFECT}')"))
        js(f"({FIND}).meta_window.unmaximize(3);1")
        check("painel volta a flutuar", wait(f"!{docked}"))
        check("restaurada volta a arredondar", wait(f"!!({FIND}).get_children().find(c=>c.toString().includes('MetaSurfaceActor')).get_effect('{EFFECT}')"))

    nemo = 'global.get_window_actors().find(a=>a.meta_window.get_wm_class()=="nemo")'
    files = subprocess.Popen(["nemo", "--no-desktop", "/usr/share"], stderr=subprocess.DEVNULL)
    check("Nemo mapeado", wait(f"!!({nemo})"))
    js(f"({nemo}).meta_window.move_resize_frame(false,60,60,820,560);1")
    time.sleep(1)
    check("Nemo tem blur abaixo da superfície", js(f"var k=({nemo}).get_children();k.length==2&&k[1].toString().includes('MetaSurfaceActor')") == "true")
    check("toda janela recebe blur", js(f"({FIND}).get_n_children()==2") == "true")
    # O efeito de cantos não pode mudar a cor de uma janela translúcida.
    fx = f"({nemo}).get_children()[1]"
    spot = tuple(round(v * shot("nemo").width / STAGE_WIDTH) for v in (80, 480))
    a = shot("nemo").getpixel(spot)
    js(f"var e={fx}.get_effect('{EFFECT}');e.enabled=false;1")
    time.sleep(0.3)
    b = shot("nemo-sem-efeito").getpixel(spot)
    js("e.enabled=true;1")
    check("cantos preservam a cor do vidro", max(abs(x - y) for x, y in zip(a, b)) <= 3, f"{a} x {b}")

    if GROUP in ("tudo", "menu"):
        js('var menu=imports.ui.main.uiGroup.get_children().find(a=>a.has_style_class_name&&a.has_style_class_name("diolinux-menu"));menu._delegate.open(false);1')
        time.sleep(0.6)
        check("blur imediatamente abaixo do menu", js("var p=menu.get_previous_sibling();p.get_n_children()==1&&p.visible&&p.width==menu.width") == "true")
        shot("menu")
        wait("imports.ui.main.getPanels().find(p=>p).actor.y>=menu.y+menu.height", 2)
        gaps = json.loads(js("JSON.stringify([menu.x,global.stage.width-menu.x-menu.width,imports.ui.main.getPanels().find(p=>p).actor.y-menu.y-menu.height])"))
        check("menu com margem na lateral e sem cobrir o painel", gaps[0] == 8 and gaps[1] >= 8 and gaps[2] >= 0, gaps)
        # Sem o conteúdo do menu sobra só fundo + blur: não pode haver borda nítida,
        # nem com uma janela translúcida (Nemo) atrás.
        js("menu.get_child().opacity=0;1")
        time.sleep(0.4)
        x, y, w, h = json.loads(js("JSON.stringify([menu.x,menu.y,menu.width,menu.height])"))
        img = shot("menu-vazio")
        k = img.width / STAGE_WIDTH
        px = img.convert("L").crop([round(v * k) for v in (x + 20, y + 20, x + w - 20, y + h - 20)])
        sharp = ImageChops.difference(px, ImageChops.offset(px, 1, 0)).crop((1, 0, px.width, px.height)).getextrema()[1]
        check("nada nítido atrás do menu", sharp <= 8, f"maior salto entre pixels vizinhos: {sharp}")
        js("menu.get_child().opacity=255;1")

        # Vazamento: abrir e fechar não pode acumular atores.
        count = "imports.ui.main.uiGroup.get_n_children()"
        # Numa avaliação só: o mouse real pode passar pela janela de teste.
        found, first, after = json.loads(js(
            'var ap=menu._delegate.launcher;ap._entry.set_text("calcul");var first=ap._selected.app.get_id();'
            'var other=ap._visibleRows().find(r=>r!==ap._selected);if(other){other.button.hover=false;other.button.hover=true}'
            'JSON.stringify([ap._visibleRows().map(r=>r.app.get_id()),first,ap._selected.app.get_id()])'))
        check("busca encontra e seleciona a Calculadora", "Calculator" in first, found)
        check("ponteiro parado não rouba a seleção da busca", after == first, after)
        js("ap._entry.set_text('');ap._openContext(ap._selected?ap._selected.app:ap._rows[0].app,ap._rows[0].button);1")
        time.sleep(0.4)
        shot("contexto")
        items = int(js("ap._context.menu.numMenuItems"))
        check("menu de contexto completo", items >= 5, f"{items} opções")

        # Pedido no pé do menu, ainda tem de aparecer inteiro e sem mexer no resto.
        size = js("JSON.stringify([menu.width,menu.height])")
        inside = js("var gp=global.get_pointer;global.get_pointer=()=>[menu.x+menu.width-4,menu.y+menu.height-4,0];"
                    "ap._closeContext();var r=ap._rows[ap._rows.length-1];ap._openContext(r.app,r.button);delete global.get_pointer;"
                    "var c=ap._context.menu.actor,z=c.get_preferred_size();c.x>=0&&c.y>=0&&c.x+z[2]<=ap._main.width&&c.y+z[3]<=ap._main.height")
        time.sleep(0.3)
        check("menu de contexto cabe inteiro no menu", inside == "true")
        check("menu de contexto não muda o tamanho do menu", js("JSON.stringify([menu.width,menu.height])") == size, size)
        js("ap._closeContext();1")

        check("foto ou ícone do usuário no rodapé", js("var av;var find=a=>{if(a.toString().includes('user-icon')||a.toString().includes('user-avatar'))av=a;a.get_children().forEach(find)};find(menu);!!av&&av.width>=32") == "true")

        spawned = js("var U=imports.misc.util,sp=U.spawnCommandLine,ran=[];U.spawnCommandLine=c=>ran.push(c);ap._userButton.emit('clicked',1);U.spawnCommandLine=sp;ran.join()+'|'+ap.menu.isOpen")
        check("clicar na foto abre a configuração de usuários e fecha o menu", spawned in ("mintsysadm --users|false", "cinnamon-settings user|false"), spawned)
        js("ap.menu.open(false);1")
        time.sleep(0.4)

        # Arrastar a alça do canto de verdade, com um ponteiro virtual.
        js("var CL=imports.gi.Clutter,vp=CL.get_default_backend().get_default_seat().create_virtual_device(CL.InputDeviceType.POINTER_DEVICE),OX=0,OY=0;"
           "var mv=(x,y)=>vp.notify_absolute_motion(global.get_current_time()*1000,x+OX,y+OY);"
           "var press=p=>vp.notify_button(global.get_current_time()*1000,CL.BUTTON_PRIMARY,p?CL.ButtonState.PRESSED:CL.ButtonState.RELEASED);mv(600,400);1")
        time.sleep(0.2)
        js("var at=global.get_pointer();OX=600-at[0];OY=400-at[1];var q=[menu.x,menu.y,menu.width,menu.height];mv(q[0]+q[2]-8,q[1]+8);1")
        for step in ("press(1)", "mv(q[0]+q[2]+30,q[1]-20)", "mv(q[0]+q[2]+52,q[1]-32)", "press(0)"):
            time.sleep(0.2)
            js(step + ";1")
        time.sleep(0.4)
        grown = json.loads(js("JSON.stringify([menu.width-q[2],menu.height-q[3],ap.popupWidth,ap.popupHeight])"))
        check("arrastar o canto redimensiona o menu e guarda o tamanho",
              abs(grown[0] - 60) <= 2 and abs(grown[1] - 40) <= 2 and grown[2] > 680 and grown[3] > 0, grown)
        js("ap._closeContext();1")
        js("menu._delegate.close(false);1"); before = js(count)
        js("for(let i=0;i<30;i++){menu._delegate.open(false);menu._delegate.close(false)};1")
        check("abrir/fechar o menu 30x não acumula atores", js(count) == before, f"{before} -> {js(count)}")

    js("imports.gi.Gio.Settings.new('org.cinnamon').set_strv('enabled-extensions',[]);1")
    check("desativar remove a extensão", wait("imports.ui.extensionSystem.runningExtensions.length==0"))
    check("desativar remove os cantos", js(f"!({FIND}).get_children().find(c=>c.toString().includes('MetaSurfaceActor')).get_effect('{EFFECT}')") == "true")
    left = js("imports.ui.main.uiGroup.get_children().filter(c=>c.name=='diolinux-blur').length")
    check("desativar remove os blurs", left == "0", left)

    check("desativar devolve o painel ao Cinnamon", js("var p=imports.ui.main.getPanels().find(p=>p);!p.has_style_class_name('diolinux-panel')&&p.translation_y==0&&!p.hasOwnProperty('get_transformed_size')") == "true")
    check("desativar remove o blur do Nemo", js(f"({nemo}).get_n_children()") == "1")

    log = pathlib.Path(os.environ["NEST_LOG"]).read_text(errors="replace")
    bad = [l for l in log.splitlines() if re.search(r"JS ERROR|LookingGlass/(error|trace)|compilation failed|Failed to link|already disposed", l)]
    check("log sem erros de JS ou de shader", not bad, " | ".join(bad[:3])[:400])
finally:
    app.terminate()
    subprocess.run(["nemo", "-q"], stderr=subprocess.DEVNULL)
print(f"\n{len(failures)} falha(s)")
sys.exit(bool(failures))
