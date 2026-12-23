#!/usr/bin/env python3
"""Diálogos abrem no lugar, seletor inteiro, tema relido por apps abertos e opções do menu.
Rodar por meio de tools/nested.sh."""
import json, pathlib, subprocess, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
from bench import MENU, ROOT, check, data, finish, js, option, python, shot


def app(*args):
    return python("dialog_window.py", *args, stdout=subprocess.PIPE, text=True)


CHILD = 'global.get_window_actors().find(a=>a.meta_window&&a.meta_window.get_title()=="dmt-filho")'

js(f"var seen=[];var pid=global.stage.connect('after-paint',()=>{{let a={CHILD};if(a&&a.visible&&a.opacity>0)seen.push([Math.round(a.x),Math.round(a.y),a.opacity])}});1")
p = app()
time.sleep(3)
seen = json.loads(js("global.stage.disconnect(pid);JSON.stringify(seen)"))
check("diálogo só aparece na posição final", len({(x, y) for x, y, _ in seen}) == 1, sorted({(x, y) for x, y, _ in seen}))
check("diálogo surge com animação", len({o for *_, o in seen}) >= 4 and seen[-1][2] == 255, [o for *_, o in seen][:8])
p.terminate()
time.sleep(0.5)

p = app("--arquivo")
time.sleep(3.5)
state = json.loads(js(f"var a={CHILD},s=a.get_children().find(c=>c.toString().includes('MetaSurfaceActor'));"
                      "JSON.stringify([s.width>global.stage.width-4||s.height>global.stage.height-4,!!s.get_effect('diolinux-rounded-corners')])"))
check("janela maior que a tela não recebe o efeito que a cortaria", state[0] != state[1], state)
p.terminate()

# Um app já aberto precisa receber o tema novo.
theme = subprocess.check_output(["gsettings", "get", "org.cinnamon.desktop.interface", "gtk-theme"], text=True).strip().strip("'")
css = pathlib.Path.home() / ".themes" / theme / "gtk-3.0/gtk.css"
original = css.read_text()
p = app("--tema")
time.sleep(1.5)
css.write_text(original + "\n@define-color diolinux_probe #010203;\n")
sys.path.insert(0, str(ROOT))
import installer
installer.reload_gtk(theme)
time.sleep(1)
p.terminate()
colors = p.communicate()[0].split("\n")
check("app aberto relê o tema", colors[0] == "sem cor" and "rgb(1,2,3)" in colors, colors)
css.write_text(original)

js(f'var ap=imports.ui.main.AppletManager.getRunningInstancesForUuid("{MENU}")[0];1')
js("ap.menu.open(false);1")
time.sleep(0.5)
first = js("ap.menu.actor.height")
js("ap.menu.close(false);ap.menu.open(false);1")
time.sleep(0.4)
check("menu tem a mesma altura na primeira e na segunda abertura", js("ap.menu.actor.height") == first, first)
check("modo lista é o padrão", js("String(ap._tiles)") == "null")
js("ap.menu.close(false);1")

for key, value in (("app-view", "grid"), ("centered", True)):
    option(MENU, key, value)
js("ap.menu.open(false);1")
time.sleep(0.6)
grid = json.loads(js("var r=ap._visibleRows().slice(0,2*ap._tileColumns).map(r=>r.button);"
                     "JSON.stringify([ap._tileColumns,r.map(b=>[b.x,b.y,b.width,b.height]),ap._appsView.width])"))
columns, tiles, width = grid
overlap = any(a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]
              for i, a in enumerate(tiles) for b in tiles[i + 1:])
check("grade tem colunas, sem itens sobrepostos nem para fora", columns >= 3 and not overlap and all(t[0] + t[2] <= width for t in tiles), f"{columns} colunas, largura {width}, {tiles[:3]}")
shot("grade")
check("grade abre com as categorias recolhidas", js("ap._categoriesView.visible+','+ap._categoryToggle.visible") == "false,true")
js("ap._categoryToggle.emit('clicked',1);1")
time.sleep(0.4)
shown = json.loads(js("JSON.stringify([ap._categoriesView.visible,ap._tileColumns])"))
check("botão revela as categorias e a grade se ajusta", shown[0] and shown[1] < columns, f"{columns} -> {shown[1]} colunas")
label = "ap._categoryToggle.get_child().get_child_at_index(1).get_first_child().text"
js("ap._categoryButtons[2].button.emit('clicked',1);1")
check("botão mostra a categoria atual", js(f"{label}==ap._categoryButtons[2].name") == "true", js(label))
shot("categorias")
js("ap.menu.close(false);ap.menu.open(false);1")
check("ao reabrir, as categorias voltam recolhidas", js("ap._categoriesView.visible") == "false")
js("ap._entry.set_text('con');1")
time.sleep(0.3)
check("busca esconde o botão de categorias", js("ap._categoryToggle.visible+','+ap._categoriesView.visible") == "false,false")
js("ap._entry.set_text('');1")
symbolic = "ap._categoryButtons.filter(({button})=>button.get_child().get_child_at_index(1).gicon).length"    # colorido = ícone original da categoria
check("categorias usam ícones simbólicos por padrão", js(symbolic) == "0")
option(MENU, "symbolic-categories", False)
shot("coloridos")
check("ícones coloridos são a alternativa", int(js(symbolic)) >= 5, js(symbolic))
center = json.loads(js("var m=ap.menu.actor,w=global.workspace_manager.get_active_workspace().get_work_area_for_monitor(0);"
                       "JSON.stringify([m.x+m.width/2-w.x-w.width/2,m.y+m.height/2-w.y-w.height/2])"))
check("menu centralizado", max(map(abs, center)) <= 2, center)
option(MENU, "app-view", "list")
check("na lista as categorias ficam sempre visíveis", js("ap._categoriesView.visible+','+ap._categoryToggle.visible") == "true,false")
option(MENU, "centered", False)
check("volta ao modo lista", js("String(ap._tiles)") == "null")
option(MENU, "menu-icon", "/usr/share/icons/hicolor/48x48/apps/blueman.png")
check("ícone do menu pode ser um arquivo", js("ap._applet_icon.icon_type==imports.gi.St.IconType.FULLCOLOR") == "true")
option(MENU, "menu-icon", "nao-existe")
check("ícone inválido usa o do Cinnamon", js("ap._applet_icon.icon_name") == "cinnamon-symbolic", js("ap._applet_icon.icon_name"))

finish()
