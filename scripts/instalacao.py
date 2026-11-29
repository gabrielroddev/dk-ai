"""Instala e remove somente os artefatos reconhecidos da edição de usuário."""
import fcntl
import os
import shlex
import shutil
import sys
import tempfile
from pathlib import Path

def install(action,edition,root,data,binpath):
    base=data/"dk-ai";base.mkdir(parents=True,exist_ok=True,mode=0o700)
    binpath.mkdir(parents=True,exist_ok=True)
    target=base/"app";launch=binpath/"dk-ai";desktop=data/"applications/br.dkai.Desktop.desktop"
    desktop.parent.mkdir(parents=True,exist_ok=True)
    for file,marker in ((launch,"# DK AI launcher"),(desktop,"X-DKAI-Managed=true")):
        if file.is_symlink() or (file.exists() and marker not in file.read_text()):
            raise ValueError(f"Já existe um arquivo de outra instalação: {file}")
    if target.exists() and not (target/".dk-ai-managed").is_file():raise ValueError("Diretório de aplicação não reconhecido.")
    with (base/"instalacao.lock").open("a") as lk:
        fcntl.flock(lk,fcntl.LOCK_EX)
        if action=="remover":
            if target.exists():shutil.rmtree(target)
            launch.unlink(missing_ok=True);desktop.unlink(missing_ok=True)
            auto=Path(os.getenv("XDG_CONFIG_HOME") or Path.home()/".config")/"autostart"/desktop.name
            if auto.is_file() and str(launch) in auto.read_text():auto.unlink()
            print("Aplicativo removido. Dados e modelos preservados em",base);return
        if target.exists():raise ValueError("DK AI já instalado. Os arquivos existentes foram preservados.")
        if any(c in str(launch) for c in ('"','\n','\r','%','\\','$','\x60')):raise ValueError("Caminho incompatível com entrada de menu.")
        with tempfile.TemporaryDirectory(dir=base) as tmp:
            stage=Path(tmp)/"app";stage.mkdir()
            shutil.copytree(root/"dkai",stage/"dkai",ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
            shutil.copyfile(root/"main.py",stage/"main.py")
            shutil.copytree(root/"scripts",stage/"scripts",ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
            if edition=="lite":
                for name in ("gamer","developer","security","investigation"):(stage/"dkai/modules"/(name+".py")).unlink()
            if edition=="complete":(stage/"dkai/modules/investigation.py").unlink()
            (stage/".dk-ai-managed").write_text(edition)
            stage.rename(target)
        wrapper="#!/bin/sh\n# DK AI launcher\nexec /usr/bin/python3 "+shlex.quote(str(target/"main.py"))+' "$@"\n'
        entry=(root/"packaging/br.dkai.Desktop.desktop").read_text().replace("Exec=dk-ai",'Exec="'+str(launch)+'"').replace("Icon=dk-ai","Icon="+str(target/"dkai/resources/dk-ai.svg"))
        try:
            with launch.open("x") as f:f.write(wrapper)
            launch.chmod(0o755)
            with desktop.open("x") as f:f.write(entry+"\nX-DKAI-Managed=true\n")
        except Exception:
            if launch.is_file() and launch.read_text()==wrapper:launch.unlink()
            shutil.rmtree(target)
            raise
        print("DK AI instalado em",target)
if __name__=="__main__":
    if os.geteuid()==0:raise SystemExit("Use sua conta de usuário.")
    try:install(sys.argv[1],sys.argv[2],*[Path(x).absolute() for x in sys.argv[3:]])
    except (ValueError,OSError) as e:raise SystemExit(str(e))
