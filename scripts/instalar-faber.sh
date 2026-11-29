#!/bin/bash
set -eu
umask 077
base=${XDG_DATA_HOME:-"$HOME/.local/share"}/dk-ai
mkdir -p "$base"
test ! -e "$base/faber" || { echo 'Faber já está instalada.'; exit 0; }
stage=$(mktemp -d "$base/.faber-XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
cd "$stage"
/usr/bin/python3 -m venv pronto/venv
pronto/venv/bin/python -m pip install 'piper-tts==1.3.0'
url=https://huggingface.co/rhasspy/piper-voices/resolve/main/pt/pt_BR/faber/medium/pt_BR-faber-medium
for ext in onnx onnx.json; do curl -fLsS --retry 2 "$url.$ext" -o "pronto/faber.$ext"; done
(cd pronto && sha256sum -c <<'SUM'
75e913eb463db0b6ac7ddf68d3e4c9ac19ace36dc3b710a81039b448352b8ffc  faber.onnx
6b6801319e5a70aa4d75c63343515f55d1cd671ecd1ac511586bc16216812261  faber.onnx.json
SUM
)
mv -T pronto "$base/faber"
echo 'Voz Faber instalada.'
