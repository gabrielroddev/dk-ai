#!/usr/bin/python3
"""Atualiza os arquivos da edição instalada, preservando o banco e modificações locais."""
import fcntl
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None

def update(root, base):
    app = base / "app"
    marker = app / ".dk-ai-managed"
    if not marker.is_file():
        raise ValueError("Instalação de usuário não encontrada. Use scripts/instalar.sh.")
    edition = marker.read_text().strip()
    manifest = {}
    for filename in ("upgrade-0.1.1.json","upgrade-0.1.2.json","upgrade-0.1.3.json","upgrade-conversa.json"):
        for rel,(old,new) in json.loads((root / "packaging" / filename).read_text()).items():
            manifest.setdefault(rel,[]).extend((old,new))
    with (base / "instalacao.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        replacements = []
        for rel, hashes in manifest.items():
            path, source = app / rel, root / rel
            if rel.startswith("dkai/modules/") and (edition=="lite" or (edition=="complete" and rel.endswith("/investigation.py"))):
                continue
            new = hashes[-1]
            if digest(source) != new:
                raise ValueError(f"Fonte divergente: {rel}.")
            current = digest(path)
            if current == new:
                continue
            if current not in hashes[:-1]:
                raise ValueError(f"Alteração local em {rel}. A atualização foi interrompida.")
            replacements.append((source, path))
        for source, path in replacements:
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=path.parent) as tmp:
                shutil.copyfile(source, tmp.name)
                os.chmod(tmp.name, source.stat().st_mode & 0o777)
                # A cópia está completa antes de substituir o destino.
                staging = Path(tmp.name + ".pronto")
                os.link(tmp.name, staging)
                os.replace(staging, path)
    print(f"DK AI {edition} atualizado. {len(replacements)} arquivo(s) alterado(s).")

if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share") / "dk-ai"
    try:
        update(root, base)
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc))
