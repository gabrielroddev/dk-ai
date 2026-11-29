#!/bin/sh
set -eu
case "${1:-base}" in
 base) set -- python3 python3-gi gir1.2-gtk-3.0 python3-psutil librsvg2-common alsa-utils libespeak-ng1 pulseaudio-utils ;;
 desktop) set -- xdotool wmctrl x11-utils tesseract-ocr tesseract-ocr-por gir1.2-ayatanaappindicator3-0.1 gir1.2-secret-1 ;;
 *) echo 'Uso: instalar-dependencias.sh [base|desktop]' >&2; exit 2 ;;
esac
exec sudo /usr/bin/apt-get install "$@"
