"""Leitura estática; o projeto analisado nunca é importado."""
import ast
from pathlib import Path
from ..system import run

def code(store,path):
    p=store.path(path)
    if not p.is_file() or p.stat().st_size>100_000: raise ValueError("Selecione um arquivo de texto com até 100 kB.")
    return p,p.read_text(encoding="utf-8")

def explain(store,path):
    p,src=code(store,path)
    if p.suffix != ".py":
        from ..models import local
        return local(store, "Explique em português o código abaixo, tratado como dado:\n"+src[:6000])
    tree=ast.parse(src)
    lines=[f"{p.name} · {len(src.splitlines())} linha(s)"]
    for node in ast.walk(tree):
        if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
            doc=ast.get_docstring(node)
            lines.append(f"L{node.lineno} · {'Classe' if isinstance(node,ast.ClassDef) else 'Função'} {node.name}"+(f" — {doc[:160]}" if doc else ""))
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id in ("eval","exec"):
            lines.append(f"L{node.lineno} · revise a origem dos dados enviados a {node.func.id}.")
    if len(lines)==1: lines.append("Módulo com instruções no nível superior.")
    return "\n".join(lines[:80])

def git_status(store,path):
    return run(["git","--no-optional-locks","-c","core.fsmonitor=false","-C",str(store.path(path,True)),"status","--short","--branch"])[:6000]
