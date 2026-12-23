#!/usr/bin/env bash
# Suíte completa: tema, instalador, extensão e site em paralelo, e busca de segredos.
cd "$(dirname "$0")/.."
out=$(mktemp -d); trap 'rm -rf -- "$out"' EXIT
python3 tests/test_theme.py >"$out/tema" 2>&1 & a=$!
python3 tests/test_installer.py >"$out/instalador" 2>&1 & b=$!
# As duas escalas em sequência: cada uma já abre duas sessões gráficas, e
# quatro juntas atrasam as animações e dão falhas falsas.
{ rc=0; tests/test-extension.sh || rc=1; echo "=== escala 125%"; NEST_SIZE=1600x1000 NEST_SCALE=1.25 tests/test-extension.sh || rc=1
  echo "=== reinstalar em uso e blur ao vivo"; export NEST_SETUP=$PWD/tests/nested-setup.sh
  NEST_SIZE=1600x1000 NEST_SCALE=1.25 timeout 60 tools/nested.sh python3 tests/live_blur_checks.py & live=$!
  timeout 60 tools/nested.sh python3 tests/reinstall_checks.py || rc=1; wait $live || rc=1
  echo "=== alinhamento e menu GTK"
  NEST_SIZE=1920x1080 NEST_SCALE=1.25 timeout 70 tools/nested.sh python3 tests/alignment_checks.py & align=$!
  NEST_SIZE=1600x1000 NEST_SCALE=1.25 NEST_SETUP=$PWD/tests/nested-setup.sh timeout 40 tools/nested.sh python3 tests/menu_checks.py || rc=1; wait $align || rc=1
  echo "=== diálogos, opções do menu e forma das janelas"
  { timeout 50 tools/nested.sh python3 tests/shape_checks.py; a=$?; timeout 40 tools/nested.sh python3 tests/layers_checks.py || a=1
    env -u NEST_SETUP timeout 75 tools/nested.sh python3 tests/wallpaper_checks.py && exit $a; } & shape=$!
  NEST_SIZE=1920x1080 NEST_SCALE=1.25 timeout 90 tools/nested.sh python3 tests/dialog_checks.py || rc=1; wait $shape || rc=1; exit $rc; } >"$out/extensao" 2>&1 & c=$!
cjs tests/rules/run.js >"$out/regras" 2>&1 & e=$!
python3 tests/test_publish.py >"$out/publicacao" 2>&1 & f=$!
gitleaks detect --no-git --source . --no-banner >"$out/gitleaks" 2>&1 & d=$!
status=0
for job in "regras $e" "tema $a" "instalador $b" "extensao $c" "publicacao $f" "gitleaks $d"; do
  read -r name pid <<<"$job"
  if wait "$pid"; then echo "PASSOU  $name"; else status=1; echo "FALHOU  $name"; grep -E "^=|FALHA|Error|FAIL" "$out/$name" || tail -30 "$out/$name"; fi
done
exit $status
