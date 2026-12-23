#!/usr/bin/env bash
# Instala o tema Diolinux para o usuário atual.
#
#   ./install.sh [light|dark] [--no-root]    instala ou atualiza (padrão: dark)
#   ./install.sh --mode light|dark           alterna claro/escuro
#   ./install.sh --uninstall                 remove e restaura o visual anterior
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

[ "$(id -u)" != 0 ] || { echo "Execute como usuário comum, sem sudo." >&2; exit 1; }
command -v cinnamon >/dev/null || { echo "Este tema requer o Cinnamon." >&2; exit 1; }

colors=/usr/share/folder-color-switcher/colors.d
mode=dark root=yes
while [ $# -gt 0 ]; do
  case $1 in
    light|dark) mode=$1 ;;
    --no-root) root=no ;;
    --mode) exec python3 installer.py mode "${2:?informe light ou dark}" ;;
    --uninstall)
      python3 installer.py uninstall
      if [ -e "$colors/Diolinux.json" ]; then
        echo "Removendo o registro de cores de pastas (pede a sua senha)…"
        sudo python3 "$PWD/installer.py" folder-colors remove || echo "Aviso: $colors/Diolinux.json não foi removido."
      fi
      echo "Tema removido."; exit ;;
    *) sed -n '2,6p' "$0"; exit 2 ;;
  esac
  shift
done

python3 installer.py install "$mode"
if [ $root = yes ] && [ -d "$colors" ] && [ ! -e "$colors/Diolinux.json" ]; then
  echo "Opcional: manter o menu de cores de pastas do Nemo (pede a sua senha)…"
  sudo python3 "$PWD/installer.py" folder-colors || echo "Aviso: sem isso, o Nemo não mostra as cores de pastas neste tema."
fi
echo "Pronto. Feche e abra o Nemo; se algo não atualizar, encerre a sessão e entre de novo."
