#!/usr/bin/env python3
"""Reinstala com o Cinnamon em execução. Rodar por meio de tools/nested.sh."""
import pathlib, subprocess, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
from bench import GLASS, MENU, ROOT, check, finish, js, launch, window

nemo = launch("nemo", "--no-desktop", "/usr/share")
time.sleep(2.5)
try:
    for mode in ("light", "dark"):
        subprocess.run([sys.executable, ROOT / "installer.py", "install", mode], check=True)
        time.sleep(2)
        check(f"{mode}: extensão ativa após reinstalar", js("imports.ui.extensionSystem.runningExtensions.join()") == GLASS)
        check(f"{mode}: um só efeito por janela", js(f"var n={window('nemo')}.get_children();n.length==2&&n[1].get_effects().length==1") == "true")
        check(f"{mode}: um só blur no painel", js(
            "var k=imports.ui.main.uiGroup.get_children(),p=imports.ui.main.getPanels().find(p=>p),i=k.indexOf(p.actor),"
            "bars=k.filter(a=>a.has_style_class_name&&a.has_style_class_name('diolinux-panel-bar'));"
            "bars.length==1&&k[i-1]==bars[0]&&k[i-2].name=='diolinux-blur'&&"
            "k.filter(a=>a.name=='diolinux-blur'&&a.y==bars[0].y&&a.width==bars[0].width).length==1") == "true")
        check(f"{mode}: menu ativo", js(f"imports.ui.main.AppletManager.getRunningInstancesForUuid('{MENU}').length") == "1")
finally:
    subprocess.run(["nemo", "-q"], stderr=subprocess.DEVNULL)
finish()
