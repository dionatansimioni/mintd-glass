#!/usr/bin/env bash
# Prepara a sessão aninhada: liga a extensão deste repositório (via symlink).
set -eu
root=$(cd "$(dirname "$0")/.." && pwd); u=diolinux-glass@diolinux.com.br
mkdir -p "$XDG_DATA_HOME/cinnamon/extensions"
ln -sfn "$root/extension/$u" "$XDG_DATA_HOME/cinnamon/extensions/$u"
gsettings set org.cinnamon enabled-extensions "['$u']"
gsettings set org.cinnamon.theme name Mint-Y-Dark-Aqua
