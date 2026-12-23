#!/usr/bin/env bash
# Fotografa o Mint original e o MintD Glass, cena por cena: OUT/before e OUT/after.
# Uso: tools/showcase.sh OUT     Depois: tools/build-site-images.py OUT
set -eu
root=$(cd "$(dirname "$0")/.." && pwd); out=${1:?informe a pasta de saída}
mkdir -p "$out"/{before,after}{,-light}
run() {    # pasta, preparação, modo, cenas, papel de parede
  SHOT_DIR="$out/$1" NEST_SETUP="$root/tests/$2-setup.sh" MODE=$3 SCENES=$4 WALLPAPER=$5 NEST_SIZE=1600x1000 \
    timeout 100 "$root/tools/nested.sh" python3 "$root/tools/showcase.py"
}
# O mesmo papel de parede nas cenas, para que só o tema mude. No modo claro, tudo
# fica como sai de fábrica, inclusive ele.
# Só uma sessão por vez pode abrir menus; em cada par, a outra não abre nenhum.
run before stock dark all "$root/wallpapers/mintd-dark.jpg" & a=$!
run after-light nested light desktop "" & b=$!
wait $a; wait $b
run after nested dark all "" & a=$!
run before-light stock light desktop "" & b=$!
wait $a; wait $b
