#!/usr/bin/env python3
"""Bancada dos testes na sessão isolada (tools/nested.sh).

Avalia JavaScript no Cinnamon aninhado, espera condições, captura a tela e soma
as verificações. Um erro na avaliação sempre interrompe o teste: uma preparação
que falha em silêncio daria resultados sem sentido.

    js(código)            valor como texto       data(código)   valor via JSON
    wait(código)          espera virar true      shot(nome)     captura (Image)
    open_menu()           abre o nosso menu
    check(nome, ok, det)  registra o resultado   finish()       confere o log e sai

Na linha de comando, avalia um código e imprime o valor (ver nest-eval.sh).
"""
import fcntl, json, os, pathlib, re, subprocess, sys, time

from gi.repository import Gio, GLib

ROOT = pathlib.Path(__file__).resolve().parent.parent
if "NEST_DIR" not in os.environ:
    sys.exit("execute por meio de tools/nested.sh")
NEST = pathlib.Path(os.environ["NEST_DIR"])
SHOTS = pathlib.Path(os.environ.get("SHOT_DIR") or NEST)
GLASS, MENU = "mintd-glass@diolinux.com.br", "mintd-menu@diolinux.com.br"
ROUNDED = "mintd-rounded-corners"
LOG_ERRORS = re.compile(r"JS ERROR|LookingGlass/(error|trace)|CRITICAL|TypeError|already registered|"
                        r"compilation failed|Failed to link|already disposed")
_failures = []
_turn = None


class EvalError(RuntimeError):
    pass


def _call(method, *args):
    return Gio.bus_get_sync(Gio.BusType.SESSION).call_sync("org.Cinnamon", "/org/Cinnamon", "org.Cinnamon", method,
        GLib.Variant(f"({'s' * len(args)})", args), None, 0, 15000, None)


def js(code):
    """Valor da última expressão, como texto. `var` cria nomes que valem nas próximas chamadas."""
    wrapped = ("(()=>{try{return JSON.stringify([true,String((0,eval)(%s))])}"
               "catch(e){return JSON.stringify([false,e+'\\n'+e.stack])}})()" % json.dumps(code))
    ok, out = _call("Eval", wrapped).unpack()
    done, value = json.loads(json.loads(out)) if ok else (False, out)
    if not done:
        raise EvalError(f"{value}\nem: {code[:300]}")
    return value


def data(expression):
    return json.loads(js(f"JSON.stringify({expression})"))


def wait(code, seconds=8):
    end = time.time() + seconds
    while time.time() < end:
        if js(code) == "true":
            return True
        time.sleep(0.1)
    return False


def option(uuid, key, value):
    """O mesmo aviso que a janela de configurações manda ao applet ou à extensão."""
    _call("updateSetting", uuid, uuid, key, json.dumps(value))
    time.sleep(0.3)


def window(wm_class):
    """Expressão JS do ator da janela com essa classe."""
    return f'global.get_window_actors().find(a=>a.meta_window&&a.meta_window.get_wm_class()=="{wm_class}")'


def surface(actor):
    """Expressão JS da superfície principal de um ator de janela."""
    return f"({actor}).get_children().find(c=>c.toString().includes('MetaSurfaceActor'))"


def frame(actor):
    """[x, y, largura, altura] da janela, sem a sombra."""
    return data(f"(f=>[f.x,f.y,f.width,f.height])(({actor}).meta_window.get_frame_rect())")


def take_turn():
    """Espera a vez de abrir menus. Um menu toma o teclado e o mouse, e a sessão
    real só os cede a um Cinnamon aninhado por vez: a trava, comum a todas as
    sessões, dura até o fim do teste."""
    global _turn
    if not _turn:
        _turn = open(NEST.parent / "dmt-menu.lock", "w")
        fcntl.flock(_turn, fcntl.LOCK_EX)


def open_menu():
    """Abre o menu e deixa o applet em `ap`."""
    take_turn()
    js(f"var ap=imports.ui.main.AppletManager.getRunningInstancesForUuid('{MENU}')[0];1")
    for _ in range(5):
        js("ap.menu.open(false);1")
        time.sleep(0.4)
        if js("ap.menu.isOpen&&ap.menuManager.grabbed") == "true":
            return
        time.sleep(1)
    raise EvalError("o menu não abriu: outro programa está usando o teclado ou o mouse com exclusividade")


def stage():
    return data("[global.stage.width,global.stage.height]")


def shot(name):
    from PIL import Image
    path = SHOTS / f"{name}.png"
    path.unlink(missing_ok=True)
    js(f'var benchDone=false;new imports.gi.Cinnamon.Screenshot().screenshot(false,"{path}",false,()=>{{benchDone=true}});1')
    if not wait("benchDone"):
        raise EvalError(f"a captura {name} não terminou")
    return Image.open(path).convert("RGB")


def scale(img):
    """Pixels da captura por pixel lógico: em telas com escala ela tem mais."""
    return img.width / stage()[0]


def launch(*args, **options):
    options.setdefault("stderr", subprocess.DEVNULL)
    return subprocess.Popen([str(a) for a in args], **options)


def python(script, *args, **options):
    """Abre uma das janelas de teste de tests/."""
    return launch(sys.executable, ROOT / "tests" / script, *args, **options)


def check(name, ok, detail=""):
    print(("ok   " if ok else "FALHA ") + name + (f"  [{detail}]" if detail != "" else ""), flush=True)
    if not ok:
        _failures.append(name)


def finish(ignore=None):
    """ignore: trecho de mensagens de erro que não são do tema."""
    log = pathlib.Path(os.environ["NEST_LOG"]).read_text(errors="replace")
    bad = [line for line in log.splitlines() if LOG_ERRORS.search(line) and not (ignore and ignore in line)]
    check("log sem erros", not bad, " | ".join(bad[:3])[:500])
    print(f"\n{len(_failures)} falha(s)")
    sys.exit(bool(_failures))


if __name__ == "__main__":
    try:
        print(js(sys.argv[1]))
    except EvalError as error:
        sys.exit(f"ERRO: {error}")
