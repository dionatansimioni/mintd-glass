#!/usr/bin/env bash
# Reinstala com o Cinnamon em execução. Rodar por meio de tools/nested.sh.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd); js="$root/tools/nest-eval.sh"; bad=0
check(){ if [ "$2" = true ]; then echo "ok   $1"; else echo "FALHA $1 [$2]"; bad=1; fi; }
nemo --no-desktop /usr/share >/dev/null 2>&1 & sleep 2.5
for mode in light dark; do
  python3 "$root/installer.py" install $mode; sleep 2
  check "$mode: extensão ativa após reinstalar" "$($js 'imports.ui.extensionSystem.runningExtensions.join()=="diolinux-glass@diolinux.com.br"')"
  check "$mode: um só efeito por janela" "$($js 'var n=global.get_window_actors().find(a=>a.meta_window.get_wm_class()=="nemo");n.get_children().length==2&&n.get_children()[1].get_effects().length==1')"
  check "$mode: um só blur no painel" "$($js 'let k=imports.ui.main.uiGroup.get_children(),p=imports.ui.main.getPanels().find(p=>p),i=k.indexOf(p),bars=k.filter(a=>a.has_style_class_name&&a.has_style_class_name("diolinux-panel-bar"));bars.length==1&&k[i-1]==bars[0]&&k[i-2].name=="diolinux-blur"&&k.filter(a=>a.name=="diolinux-blur"&&a.y==bars[0].y&&a.width==bars[0].width).length==1')"
  check "$mode: menu ativo" "$($js 'imports.ui.main.AppletManager.getRunningInstancesForUuid("diolinux-menu@diolinux.com.br").length==1')"
done
errors=$(grep -E "JS ERROR|LookingGlass/(error|trace)|TypeError|already registered|compilation failed|already disposed" "$NEST_LOG" | head -5 || true)
[ -z "$errors" ] && check "log sem erros" true || check "log sem erros" "$errors"
nemo -q || true
exit $bad
