#!/bin/sh
set -eu
root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
exec /usr/bin/python3 "$root/scripts/instalacao.py" remover complete "$root" "${XDG_DATA_HOME:-$HOME/.local/share}" "${DKAI_BINDIR:-$HOME/.local/bin}"
