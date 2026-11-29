#!/bin/sh
set -eu
umask 077
base=${XDG_DATA_HOME:-"$HOME/.local/share"}/dk-ai
mkdir -p "$base"
stage=$(mktemp -d "$base/.desktop-XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
test ! -e "$base/ferramentas" || { echo 'Ferramentas já instaladas.'; exit 0; }
cd "$stage"
# O APT valida os hashes usando o índice assinado da distribuição.
apt-get download xdotool libxdo3 tesseract-ocr libtesseract5 liblept5 tesseract-ocr-por
for archive in ./*.deb; do dpkg-deb -x "$archive" tree; done
mkdir -p pronto/bin pronto/lib pronto/tessdata pronto/licencas
cp tree/usr/bin/xdotool tree/usr/bin/tesseract pronto/bin/
cp -a tree/usr/lib/*/libxdo.so* tree/usr/lib/*/libtesseract.so* tree/usr/lib/*/liblept.so* pronto/lib/
cp tree/usr/share/tesseract-ocr/*/tessdata/por.traineddata pronto/tessdata/
for item in tree/usr/share/doc/*/copyright; do
    name=$(basename "$(dirname "$item")"); cp -L "$item" "pronto/licencas/$name"
done
LD_LIBRARY_PATH="$stage/pronto/lib" "$stage/pronto/bin/tesseract" --version >/dev/null
LD_LIBRARY_PATH="$stage/pronto/lib" "$stage/pronto/bin/xdotool" --version >/dev/null
mv -T pronto "$base/ferramentas"
echo "Ferramentas do desktop instaladas em $base/ferramentas"
