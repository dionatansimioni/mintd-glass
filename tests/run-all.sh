#!/usr/bin/env bash
# Suíte completa: tema, instalador e extensão em paralelo, e busca de segredos.
cd "$(dirname "$0")/.."
out=$(mktemp -d); trap 'rm -rf -- "$out"' EXIT
python3 tests/test_theme.py >"$out/tema" 2>&1 & a=$!
python3 tests/test_installer.py >"$out/instalador" 2>&1 & b=$!
tests/test-extension.sh >"$out/extensao" 2>&1 & c=$!
gitleaks detect --no-git --source . --no-banner >"$out/gitleaks" 2>&1 & d=$!
status=0
for job in "tema $a" "instalador $b" "extensao $c" "gitleaks $d"; do
  read -r name pid <<<"$job"
  if wait "$pid"; then echo "PASSOU  $name"; else status=1; echo "FALHOU  $name"; tail -30 "$out/$name"; fi
done
exit $status
