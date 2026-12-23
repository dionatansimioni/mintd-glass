#!/usr/bin/env bash
# Executa um Cinnamon aninhado e ISOLADO da sessão do usuário.
#
# Configuração, dados, cache, dconf e D-Bus são próprios e descartáveis, então
# uma extensão com defeito não derruba nem altera a sessão real.
#
# Uso: tools/nested.sh COMANDO [ARGS...]
#   COMANDO roda dentro da sessão aninhada, depois que o Cinnamon responde.
#   Variáveis disponíveis para ele: NEST_DIR, WAYLAND_DISPLAY, XDG_*.
#   NEST_LOG  arquivo de log do Cinnamon (padrão: $NEST_DIR/cinnamon.log)
#   NEST_SETUP script opcional executado antes de o Cinnamon iniciar
set -euo pipefail

[ $# -ge 1 ] || { sed -n '2,13p' "$0"; exit 2; }

# Caminho curto: sockets Unix têm limite de 108 caracteres.
NEST_DIR=$(mktemp -d "${XDG_RUNTIME_DIR:?}/dmt.XXXX")
trap 'rm -rf -- "$NEST_DIR" 2>/dev/null || true' EXIT
mkdir -p "$NEST_DIR"/{config,data,cache,run}
chmod 700 "$NEST_DIR/run"

export NEST_DIR NEST_LOG="${NEST_LOG:-$NEST_DIR/cinnamon.log}"
export XDG_CONFIG_HOME="$NEST_DIR/config" XDG_DATA_HOME="$NEST_DIR/data"
export XDG_CACHE_HOME="$NEST_DIR/cache" XDG_RUNTIME_DIR="$NEST_DIR/run"
export MUFFIN_DEBUG_DUMMY_MODE_SPECS="${NEST_SIZE:-1280x800}"
unset WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS

dbus-run-session -- bash -c '
  set -u
  [ -z "${NEST_SETUP:-}" ] || "$NEST_SETUP" || exit 1
  cinnamon --wayland --nested --sm-disable >"$NEST_LOG" 2>&1 &
  pid=$!
  trap "kill $pid 2>/dev/null; wait $pid 2>/dev/null" EXIT
  for _ in $(seq 60); do
    kill -0 $pid 2>/dev/null || { echo "Cinnamon aninhado encerrou:" >&2; tail -20 "$NEST_LOG" >&2; exit 1; }
    out=$(gdbus call --session --dest org.Cinnamon --object-path /org/Cinnamon \
          --method org.Cinnamon.Eval "global.stage.width" 2>/dev/null) && case $out in "(true"*) break;; esac
    sleep 0.5
  done
  WAYLAND_DISPLAY=$(cd "$XDG_RUNTIME_DIR" && ls -d wayland-? | head -1); export WAYLAND_DISPLAY
  sleep 2
  "$@"
' nested "$@" 2> >(grep -vE '^$|dbus-daemon|Gdk-Message|MESA-|portal|clockenstein|SpiRegistry' >&2)
