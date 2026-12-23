#!/usr/bin/env bash
# Testa a extensão em um Cinnamon aninhado e isolado (~20 s).
# SHOT_DIR=pasta guarda as capturas.
cd "$(dirname "$0")/.."
NEST_SETUP=${NEST_SETUP:-$PWD/tests/nested-setup.sh} exec timeout 90 tools/nested.sh python3 tests/extension_checks.py
