"""Casos defensivos, escopo documental e comparação offline de evidências."""
import json
from datetime import datetime
from pathlib import Path
from ..state import now
from . import security

def case(store,description):
    if not description or len(description)>2400:raise ValueError("Informe o escopo e a referência da autorização.")
    return f"Escopo #{store.add('escopo',description)} registrado."

def evidence(store,source_and_note):
    source,sep,note=source_and_note.partition("|")
    if not sep or not source.strip() or not note.strip():raise ValueError("Use «registrar evidência FONTE | observação»")
    record={"fonte":source.strip(),"observação":note.strip(),"data":now(),"confiança":"relato do operador; requer verificação"}
    return f"Evidência #{store.add('evidência',json.dumps(record,ensure_ascii=False))} salva."

def report(store):
    payload={"data":now(),"fontes":["/proc","sockets visíveis ao usuário","observações locais"],
             "auditoria":security.audit(store),"escopos":[r["body"] for r in store.items("escopo")],
             "evidências":[json.loads(r["body"]) for r in store.items("evidência")]}
    path=store.folder/("relatorio-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f")+".json")
    with path.open("x",encoding="utf-8") as f:json.dump(payload,f,ensure_ascii=False,indent=2)
    return f"Relatório criado em {path}."
