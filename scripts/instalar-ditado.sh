#!/bin/sh
set -eu
umask 077
base=${XDG_DATA_HOME:-"$HOME/.local/share"}/dk-ai
mkdir -p "$base"
test ! -e "$base/ditado" || { echo 'Ditado já instalado.'; exit 0; }
stage=$(mktemp -d "$base/.ditado-XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
cd "$stage"
command -v cmake >/dev/null || { echo 'Instale cmake e build-essential para compilar o reconhecedor.' >&2; exit 1; }
curl -fLsS --retry 2 https://codeload.github.com/ggml-org/whisper.cpp/tar.gz/refs/tags/v1.7.6 -o fonte.tgz
echo '166140e9a6d8a36f787a2bd77f8f44dd64874f12dd8359ff7c1f4f9acb86202e  fonte.tgz' | sha256sum -c
tar -xzf fonte.tgz
cmake -S whisper.cpp-1.7.6 -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DWHISPER_BUILD_TESTS=OFF -DGGML_NATIVE=OFF -DGGML_CCACHE=OFF
cmake --build build --target whisper-cli -j 2
mkdir pronto
cp build/bin/whisper-cli whisper.cpp-1.7.6/LICENSE pronto/
curl -fLsS --retry 2 https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base-q5_1.bin -o pronto/modelo.bin
echo '422f1ae452ade6f30a004d7e5c6a43195e4433bc370bf23fac9cc591f01a8898  pronto/modelo.bin' | sha256sum -c
mv -T pronto "$base/ditado"
echo 'Ditado local instalado.'
