"""Extensões declarativas sem execução de código."""
import json
import re

ALLOWED={"ram","monitor","tasks","audit","connections","updates","gamer_status","memories"}

def install(store, path):
    from pathlib import Path
    p=Path(path)
    if not p.is_file() or p.stat().st_size>16384: raise ValueError("Manifesto inválido ou maior que 16 kB.")
    d=json.loads(p.read_text())
    if not isinstance(d,dict): raise ValueError("O manifesto precisa ser um objeto JSON.")
    for k in ("name","version","description","command","tool"):
        if not isinstance(d.get(k),str) or not 0<len(d[k])<=160: raise ValueError("Campo de extensão inválido: "+k)
    if not re.fullmatch(r"[a-z0-9-]{1,40}",d["name"]) or d["tool"] not in ALLOWED:
        raise ValueError("Identificador ou ferramenta não permitida.")
    if not re.fullmatch(r"[a-z0-9 ]{2,45}",d["command"]): raise ValueError("Use letras minúsculas sem acentos no comando.")
    with store.db:
        store.db.execute("insert into extensions(name,manifest) values(?,?)",(d["name"],json.dumps(d)))
    return "Extensão instalada e desativada."

def mapping(store):
    return {d["command"]:d["tool"] for row in store.db.execute("select manifest from extensions where active=1 order by name") for d in [json.loads(row[0])]}
