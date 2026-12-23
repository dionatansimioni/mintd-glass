#!/usr/bin/env bash
# Prepara a sessão aninhada usando o próprio instalador.
# MODE=light|dark (padrão dark); WALLPAPER=arquivo opcional.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)
python3 "$root/installer.py" install "${MODE:-dark}"
# No Wayland o GTK lê as chaves do GNOME; na sessão real o
# cinnamon-settings-daemon as sincroniza, mas ele não roda aqui.
for key in gtk-theme icon-theme font-name; do
  gsettings set org.gnome.desktop.interface $key "$(gsettings get org.cinnamon.desktop.interface $key)"
done
[ -z "${WALLPAPER:-}" ] || gsettings set org.cinnamon.desktop.background picture-uri "file://$WALLPAPER"
