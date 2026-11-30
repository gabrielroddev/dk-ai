#!/usr/bin/python3
"""Gera pacotes Debian independentes, sem instalar no sistema de build."""
import argparse
from pathlib import Path
import tempfile
import shutil
import subprocess
ROOT=Path(__file__).resolve().parent.parent
VERSION="0.1.3"
MODULES={"developer":"developer","gamer":"gamer","security":"defesa","investigation":"investigacao"}
DEPS="python3 (>= 3.10), python3-gi, gir1.2-gtk-3.0, python3-psutil, librsvg2-common"
def write(path,data,mode=0o644):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(data);path.chmod(mode)
def build(out):
    out.mkdir(parents=True,exist_ok=True)
    common="dk-ai-core (= "+VERSION+")"
    pkgs={"dk-ai-core":(DEPS,"Núcleo, interface GTK, produtividade, mascote e adaptadores de voz e IA.")}
    for module,suffix in MODULES.items():
        dep=common+(", dk-ai-defesa (= "+VERSION+")" if module=="investigation" else "")
        pkgs["dk-ai-"+suffix]=(dep,"Módulo "+suffix+" para o DK AI.")
    pkgs.update({"dk-ai-lite":(common,"Edição leve do DK AI."),
        "dk-ai-complete":(common+", dk-ai-developer, dk-ai-gamer, dk-ai-defesa","Desenvolvimento, jogos e auditoria local."),
        "dk-ai-security":("dk-ai-complete (= "+VERSION+"), dk-ai-investigacao","Escopos documentais, evidências e relatórios de investigação.")})
    for name,(deps,desc) in pkgs.items():
        with tempfile.TemporaryDirectory() as tmp:
            stage=Path(tmp)
            control=f"Package: {name}\nVersion: {VERSION}\nArchitecture: all\nSection: utils\nPriority: optional\nMaintainer: DK AI <307317652+gabrielroddev@users.noreply.github.com>\nDepends: {deps}\n"
            if name=="dk-ai-core":control+="Recommends: alsa-utils, libespeak-ng1, pulseaudio-utils\nSuggests: xdotool, wmctrl, tesseract-ocr-por, gir1.2-secret-1, gir1.2-ayatanaappindicator3-0.1\n"
            write(stage/"DEBIAN/control",control+f"Description: DK AI para Linux Mint\n {desc}\n")
            base=stage/"usr/lib/dk-ai"
            if name=="dk-ai-core":
                shutil.copytree(ROOT/"dkai",base/"dkai",ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
                for k in MODULES:(base/"dkai/modules"/(k+".py")).unlink()
                shutil.copyfile(ROOT/"main.py",base/"main.py")
                write(stage/"usr/bin/dk-ai",'#!/bin/sh\nexec /usr/bin/python3 /usr/lib/dk-ai/main.py "$@"\n',0o755)
                for src,dest in [(ROOT/"packaging/br.dkai.Desktop.desktop","usr/share/applications/br.dkai.Desktop.desktop"),
                                 (ROOT/"dkai/resources/dk-ai.svg","usr/share/icons/hicolor/scalable/apps/dk-ai.svg")]:
                    path=stage/dest;path.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,path)
                for f in ["runtime.py","instalar-conversa.py","instalar-voz.sh","instalar-modelo.sh","instalar-dependencias.sh","instalar-desktop-local.sh","instalar-ditado.sh","instalar-faber.sh"]:
                    path=base/"scripts"/f;path.parent.mkdir(exist_ok=True);shutil.copy2(ROOT/"scripts"/f,path)
            for k,suffix in MODULES.items():
                if name=="dk-ai-"+suffix:
                    folder=base/"dkai/modules";folder.mkdir(parents=True);shutil.copyfile(ROOT/"dkai/modules"/(k+".py"),folder/(k+".py"))
            doc=stage/"usr/share/doc"/name;doc.mkdir(parents=True)
            shutil.copyfile(ROOT/"LICENSE",doc/"copyright")
            if name=="dk-ai-core":shutil.copyfile(ROOT/"README.md",doc/"README.pt.md")
            subprocess.run(["dpkg-deb","--root-owner-group","--build",str(stage),str(out/f"{name}_{VERSION}_all.deb")],check=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("destino",type=Path);build(p.parse_args().destino)
