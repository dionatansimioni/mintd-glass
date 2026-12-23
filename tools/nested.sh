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
# O portal demora a desmontar run/doc; insistir para não deixar restos na RAM.
cleanup() {
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    rm -rf --one-file-system -- "$NEST_DIR" 2>/dev/null && return
    sleep 0.2
  done
  echo "Aviso: não foi possível apagar $NEST_DIR" >&2
}
trap cleanup EXIT
mkdir -p "$NEST_DIR"/{config,data,cache,run,home/Desktop}
chmod 700 "$NEST_DIR/run"

NEST_TOOLS=$(cd "$(dirname "$0")" && pwd)
export NEST_TOOLS HOST_DISPLAY="${DISPLAY:-}"
export NEST_DIR NEST_LOG="${NEST_LOG:-$NEST_DIR/cinnamon.log}"
# HOME também: o instalador grava em ~/.themes.
export XAUTHORITY="${XAUTHORITY:-$HOME/.Xauthority}" HOME="$NEST_DIR/home"
export XDG_CONFIG_HOME="$NEST_DIR/config" XDG_DATA_HOME="$NEST_DIR/data"
export XDG_CACHE_HOME="$NEST_DIR/cache" XDG_RUNTIME_DIR="$NEST_DIR/run"
export MUFFIN_DEBUG_DUMMY_MODE_SPECS="${NEST_SIZE:-1280x800}"
export MUFFIN_DEBUG_DUMMY_MONITOR_SCALES="${NEST_SCALE:-1}" MUTTER_DEBUG_DUMMY_MONITOR_SCALES="${NEST_SCALE:-1}"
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
  # Apps X11 devem abrir aqui dentro, e não na tela real do usuário.
  DISPLAY=$("$NEST_TOOLS/nest-eval.sh" "imports.gi.GLib.getenv(\"DISPLAY\")"); export DISPLAY
  [ "$DISPLAY" != "$HOST_DISPLAY" ] || { echo "DISPLAY aninhado não encontrado" >&2; exit 1; }
  sleep 2
  "$@"
' nested "$@" 2> >(grep -vE '^$|dbus-daemon|Gdk-Message|MESA-|portal|clockenstein|SpiRegistry' >&2)
