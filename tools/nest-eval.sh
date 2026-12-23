#!/usr/bin/env bash
# Avalia JavaScript no Cinnamon aninhado e imprime o valor da última expressão.
# Usar apenas dentro de tools/nested.sh. Uso: nest-eval.sh 'código' | -f arquivo.js
set -euo pipefail
if [ "$1" = -f ]; then code=$(cat "$2"); else code=$1; fi
exec python3 -I "$(dirname "$(readlink -f "$0")")/bench.py" "$code"
