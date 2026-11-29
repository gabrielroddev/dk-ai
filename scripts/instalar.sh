#!/bin/sh
set -eu
edition=${1:-complete}
case "$edition" in lite|complete|security) ;; *) echo 'Edição inválida' >&2; exit 2;; esac
root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
data=${XDG_DATA_HOME:-"$HOME/.local/share"}
bindir=${DKAI_BINDIR:-"$HOME/.local/bin"}
exec /usr/bin/python3 "$root/scripts/instalacao.py" instalar "$edition" "$root" "$data" "$bindir"
