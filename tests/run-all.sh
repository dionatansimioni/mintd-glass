#!/usr/bin/env bash
# Suíte completa: tema, instalador e extensão em paralelo, e busca de segredos.
cd "$(dirname "$0")/.."
out=$(mktemp -d); trap 'rm -rf -- "$out"' EXIT
python3 tests/test_theme.py >"$out/tema" 2>&1 & a=$!
python3 tests/test_installer.py >"$out/instalador" 2>&1 & b=$!
# As duas escalas em sequência: quatro sessões gráficas juntas pesam demais.
{ rc=0; tests/test-extension.sh || rc=1; echo "=== escala 125%"; NEST_SIZE=1600x1000 NEST_SCALE=1.25 tests/test-extension.sh || rc=1
  echo "=== reinstalar em uso e blur ao vivo"; export NEST_SETUP=$PWD/tests/nested-setup.sh
  NEST_SIZE=1600x1000 NEST_SCALE=1.25 timeout 60 tools/nested.sh python3 tests/live_blur_checks.py & live=$!
  timeout 60 tools/nested.sh tests/reinstall_checks.sh || rc=1; wait $live || rc=1
  echo "=== menu GTK"; NEST_SIZE=1600x1000 NEST_SCALE=1.25 NEST_SETUP=$PWD/tests/nested-setup.sh timeout 40 tools/nested.sh python3 tests/menu_checks.py || rc=1; exit $rc; } >"$out/extensao" 2>&1 & c=$!
gitleaks detect --no-git --source . --no-banner >"$out/gitleaks" 2>&1 & d=$!
status=0
for job in "tema $a" "instalador $b" "extensao $c" "gitleaks $d"; do
  read -r name pid <<<"$job"
  if wait "$pid"; then echo "PASSOU  $name"; else status=1; echo "FALHOU  $name"; grep -E "^=|FALHA|Error|FAIL" "$out/$name" || tail -30 "$out/$name"; fi
done
exit $status
