#!/usr/bin/env bash
# Avalia JavaScript no Cinnamon aninhado. Usar apenas dentro de tools/nested.sh.
# Uso: nest-eval.sh 'código'  |  nest-eval.sh -f arquivo.js
# O valor da última expressão é impresso; exceções aparecem como "ERRO: ...".
set -euo pipefail
: "${NEST_DIR:?execute por meio de tools/nested.sh}"
if [ "$1" = -f ]; then code=$(cat "$2"); else code=$1; fi
python3 -I - "$code" <<'PY'
import json, sys
from gi.repository import Gio, GLib
code = "(()=>{try{return String((0,eval)(%s))}catch(e){return 'ERRO: '+e+'\\n'+e.stack}})()" % json.dumps(sys.argv[1])
bus = Gio.bus_get_sync(Gio.BusType.SESSION)
ok, out = bus.call_sync("org.Cinnamon", "/org/Cinnamon", "org.Cinnamon", "Eval",
    GLib.Variant("(s)", (code,)), None, 0, 15000, None).unpack()
out = json.loads(out) if ok and out else out
print(out)
sys.exit(0 if ok and not str(out).startswith("ERRO") else 1)
PY
