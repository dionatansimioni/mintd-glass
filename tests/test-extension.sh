#!/usr/bin/env bash
# Testa a extensão em Cinnamons aninhados e isolados. Os grupos "janelas" e
# "menu" rodam em paralelo, cada um na sua sessão.
# NEST_SCALE=1.25 testa com escala fracionada. SHOT_DIR=pasta guarda as capturas.
cd "$(dirname "$0")/.."
export NEST_SETUP=${NEST_SETUP:-$PWD/tests/nested-setup.sh}
out=$(mktemp -d); trap 'rm -rf -- "$out"' EXIT
declare -A pid
for g in janelas menu; do
  timeout 90 tools/nested.sh python3 tests/extension_checks.py $g >"$out/$g" 2>&1 & pid[$g]=$!
done
status=0
for g in janelas menu; do
  rc=0; wait "${pid[$g]}" || rc=$?
  echo "== $g"; grep -E '^(ok|FALHA|[0-9]+ falha)' "$out/$g"
  [ $rc = 0 ] || { status=1; tail -15 "$out/$g"; }
done
exit $status
