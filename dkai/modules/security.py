"""Auditoria defensiva limitada à máquina local."""
import hashlib
import json
import os
import shutil
from pathlib import Path
from datetime import datetime
import psutil
from ..system import run

def connections():
    try:
        rows=psutil.net_connections(kind="inet")
    except (PermissionError,psutil.AccessDenied):
        return "Visibilidade limitada à fonte ss do usuário.\n"+run(["ss","-H","-tunap"])[:6000]
    listen=[r for r in rows if r.status=="LISTEN"]
    established=[r for r in rows if r.status=="ESTABLISHED"]
    lines=[f"{len(listen)} escuta(s) TCP e {len(established)} conexão(ões) estabelecida(s) visíveis."]
    for r in sorted(listen,key=lambda x:x.laddr.port)[:30]:
        lines.append(f"Escuta {r.laddr.ip}:{r.laddr.port} · PID {r.pid or 'indisponível'}")
    for r in established[:20]:
        if r.raddr: lines.append(f"Conexão com {r.raddr.ip}:{r.raddr.port} · PID {r.pid or 'indisponível'}")
    return "\n".join(lines+["Uma porta ou conexão isolada não confirma comprometimento. Confira o processo e o uso esperado."])

def audit(store):
    mode=oct(store.base.stat().st_mode & 0o777)
    lines=[f"Auditoria local · {datetime.now():%d/%m/%Y %H:%M}",f"Fonte: /proc e sistema de arquivos · {len(psutil.pids())} processos visíveis.",
        f"Diretório privado DK: {mode} · "+("restrito ao proprietário" if mode=="0o700" else "revisar permissões")]
    tools=["clamscan","lynis","suricata","ufw","fail2ban-client","journalctl","trivy","oscap","yara"]
    lines+=["Ferramentas presentes: "+(", ".join(t for t in tools if shutil.which(t)) or "nenhuma"),connections()]
    return "\n".join(lines)

def training(store):
    from tempfile import mkdtemp
    folder=Path(mkdtemp(prefix="exercicio-",dir=store.folder))
    f=folder/"amostra.txt"
    f.write_text("Registro inicial do exercício.\n")
    digest=hashlib.sha256(f.read_bytes()).hexdigest()
    (folder/"integridade.json").write_text(json.dumps({"arquivo":f.name,"sha256":digest},indent=2))
    return f"Exercício de integridade criado em {folder}. Edite amostra.txt e use «verificar laboratório {folder}»."

def verify(store,path):
    folder=store.path(path,directory=True)
    manifest=store.path(folder/"integridade.json")
    sample=store.path(folder/"amostra.txt")
    if manifest.stat().st_size>4096 or sample.stat().st_size>2**20: raise ValueError("Amostra grande demais.")
    expected=json.loads(manifest.read_text())["sha256"]
    actual=hashlib.sha256(sample.read_bytes()).hexdigest()
    return ("Integridade verificada." if actual==expected else "Alteração detectada na amostra.")+f"\nSHA-256 observado: {actual}"
