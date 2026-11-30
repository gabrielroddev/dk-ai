#!/bin/bash
set -eu
edition=${1:-complete}
folder=${2:-.}
case "$edition" in
 lite) names=(core lite);;
 complete) names=(core developer gamer defesa complete);;
 security) names=(core developer gamer defesa investigacao complete security);;
 *) echo 'Use lite, complete ou security.' >&2; exit 2;;
esac
packages=()
for name in "${names[@]}"; do
    file="$folder/dk-ai-${name}_0.1.3_all.deb"
    test -f "$file" || { echo "Pacote ausente: $file" >&2; exit 1; }
    packages+=("$(realpath "$file")")
done
exec sudo /usr/bin/apt-get install "${packages[@]}"
