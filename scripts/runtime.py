#!/usr/bin/python3
"""Baixa artefatos fixados, confere SHA-256 e ativa cada conjunto completo."""
import argparse
import fcntl
import hashlib
import os
import shutil
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

V="https://files.pythonhosted.org/packages/fc/ca/83398cfcd557360a3d7b2d732aee1c5f6999f68618d1645f38d53e14c9ff/vosk-0.3.45-py3-none-manylinux_2_12_x86_64.manylinux2010_x86_64.whl"
FILES={
 "vosk.whl":(V,"25e025093c4399d7278f543568ed8cc5460ac3a4bf48c23673ace1e25d26619f"),
 "pt.zip":("https://alphacephei.com/vosk/models/vosk-model-small-pt-0.3.zip","6e1ce909032e1afa7a88e68a3d628ecafff302bdf195befab308826c395e93b7"),
 "llama.tar.gz":("https://github.com/ggml-org/llama.cpp/releases/download/b7830/llama-b7830-bin-ubuntu-x64.tar.gz","4b2f34d2b7999dfa5f668abcd31791f3066a774b7749ccaa96175fc8fb29ad79"),
 "coder-3b.gguf":("https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct-GGUF/resolve/main/qwen2.5-coder-3b-instruct-q4_k_m.gguf","724fb256bec1ff062b2f65e4569e871ad2e95ab2a3989723d1769c54294730b7"),
 "qwen.gguf":("https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf","74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"),
 "qwen15.gguf":("https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf","6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e")}

def obtain(name,folder,cache):
    url,digest=FILES[name];p=cache/name if cache and (cache/name).is_file() else folder/name
    if not p.exists():
        with urllib.request.urlopen(url,timeout=100) as r,p.open("xb") as w:shutil.copyfileobj(r,w)
    checksum=hashlib.sha256()
    with p.open("rb") as f:
        while block:=f.read(1048576):checksum.update(block)
    if checksum.hexdigest()!=digest:raise ValueError("SHA-256 divergente: "+name)
    return p

def voice(tmp,dest,cache):
    with zipfile.ZipFile(obtain("vosk.whl",tmp,cache)) as z:
        with z.open("vosk/libvosk.so") as r,(dest/"libvosk.so").open("wb") as w:shutil.copyfileobj(r,w)
    with zipfile.ZipFile(obtain("pt.zip",tmp,cache)) as z:
        for item in z.infolist():
            parts=Path(item.filename).parts
            if not parts or parts[0]!="vosk-model-small-pt-0.3" or ".." in parts:raise ValueError("Caminho inesperado no modelo.")
            path=dest/"modelo"/Path(*parts[1:])
            if item.is_dir():path.mkdir(parents=True,exist_ok=True);continue
            path.parent.mkdir(parents=True,exist_ok=True)
            with z.open(item) as r,path.open("wb") as w:shutil.copyfileobj(r,w)

def model(tmp,dest,cache,version):
    filename="qwen.gguf" if version=="0.5b" else "qwen15.gguf"
    gguf=obtain(filename,tmp,cache)
    shutil.copyfile(gguf,dest/"qwen.gguf")
    engine(tmp,dest,cache)
    (dest/"versao.txt").write_text("Qwen2.5-"+version+"-Instruct Q4_K_M · llama.cpp b7830\n")

def engine(tmp,dest,cache):
    # O arquivo oficial contém outros utilitários. Extraia apenas o motor CPU e suas bibliotecas.
    lib=dest/"llama";lib.mkdir()
    with tarfile.open(obtain("llama.tar.gz",tmp,cache)) as archive:
        for member in archive:
            name=Path(member.name).name
            if not(name in ("llama-completion","llama-server","LICENSE") or (name.startswith("lib") and ".so" in name and "rpc" not in name)):continue
            if member.isfile():
                with archive.extractfile(member) as r,(lib/name).open("wb") as w:shutil.copyfileobj(r,w)
                if name in ("llama-completion","llama-server"):(lib/name).chmod(0o700)
            elif member.issym() and member.linkname==Path(member.linkname).name:
                (lib/name).symlink_to(member.linkname)

def main():
    p=argparse.ArgumentParser();p.add_argument("kind",choices=["voz","modelos","codigo"]);p.add_argument("--modelo",choices=["0.5b","1.5b"],default="1.5b")
    p.add_argument("--cache",type=Path);args=p.parse_args()
    base=Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share")/"dk-ai"
    base.mkdir(parents=True,exist_ok=True,mode=0o700);os.umask(0o077)
    dest=base/args.kind
    with (base/"instalacao.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if dest.exists():raise SystemExit(f"Já existe {dest}. A instalação foi preservada.")
        with tempfile.TemporaryDirectory(dir=base) as stage:
            tmp=Path(stage);new=tmp/"pronto";new.mkdir()
            if args.kind=="voz":voice(tmp,new,args.cache)
            elif args.kind=="codigo":shutil.copyfile(obtain("coder-3b.gguf",tmp,args.cache),new/"coder-3b.gguf")
            else:model(tmp,new,args.cache,args.modelo)
            new.rename(dest)
    print("Instalado em",dest)
if __name__=="__main__":main()
