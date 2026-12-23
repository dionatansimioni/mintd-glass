#!/usr/bin/env bash
# Prepara a sessão aninhada com o Mint como ele vem, para comparar.
# MODE=light|dark; WALLPAPER=arquivo opcional.
set -eu
# De fábrica, os apps são claros e o painel é escuro.
if [ "${MODE:-dark}" = dark ]; then
  gsettings set org.cinnamon.desktop.interface gtk-theme Mint-Y-Dark-Aqua
  gsettings set org.x.apps.portal color-scheme prefer-dark
fi
for key in gtk-theme icon-theme font-name; do
  gsettings set org.gnome.desktop.interface $key "$(gsettings get org.cinnamon.desktop.interface $key)"
done
[ -z "${WALLPAPER:-}" ] || gsettings set org.cinnamon.desktop.background picture-uri "file://$WALLPAPER"
