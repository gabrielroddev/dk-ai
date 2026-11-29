"""Leitura estática; o projeto analisado nunca é importado."""
import ast
import re
from ..system import run

def code(store,path):
    p=store.path(path)
    if not p.is_file() or p.stat().st_size>100_000: raise ValueError("Selecione um arquivo de texto com até 100 kB.")
    return p,p.read_text(encoding="utf-8")

def excerpt(src,limit,question):
    if len(src)<=limit:return src
    # Nomes de funções e identificadores citados merecem prioridade em arquivos longos.
    names=re.findall(r"(?m)^\s*(?:async\s+)?(?:def|class|function|fn|func)\s+([a-zA-Z_]\w*)",src)
    for name in names:
        if re.search(r"\b"+re.escape(name)+r"\b",question,re.I):
            pos=re.search(r"(?m)^.*?\b(?:def|class|function|fn|func)\s+"+re.escape(name)+r"\b",src).start()
            line=src.count("\n",0,pos)+1
            return f"[… trecho a partir da linha {line} …]\n"+src[pos:pos+limit]
    half=limit//2
    return src[:half]+"\n[… trecho intermediário omitido …]\n"+src[-half:]

def explain(store,path,on_text=None,on_context=None):
    p,src=code(store,path)
    return analyze(store,src,p.suffix.lstrip("."),"Explique o que este código faz.",p.name,on_text,on_context)

def snippet(store,message,on_text=None,on_context=None):
    fenced=re.search(r"```([^\n`]*)\n(.*?)(?:\n?```|$)",message,re.S)
    if fenced:
        question=(message[:fenced.start()]+" "+message[fenced.end():]).strip()
        lang,src=fenced.groups()
    elif inline:=re.search(r"`([^`\n]+)`",message):
        question=message[:inline.start()]+" "+message[inline.end():]
        lang,src="",inline.group(1)
    else:
        question,_,src=message.partition("\n")
        if not re.match(r"^(?:expli|analis|revis|o que|como|por que)",question,re.I):
            src=message
            question=""
        lang=""
    return analyze(store,src,lang,question or "Explique este trecho.","",on_text,on_context)

def analyze(store,src,lang,question,name,on_text,on_context):
    from .. import models
    if not src.strip():raise ValueError("Cole o código que quer analisar.")
    lines=[]
    python=lang.lower() in ("python","py") or (not lang and re.search(r"(?m)^\s*(?:def |async def |class |from \S+ import |import \w+|print\()",src))
    if python:
        try:
            tree=ast.parse(src)
        except SyntaxError as error:
            return f"O Python encontrou um erro de sintaxe na linha {error.lineno} ({error.msg}).\n{(error.text or '').rstrip()}"
        for node in ast.walk(tree):
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
                typ="Classe" if isinstance(node,ast.ClassDef) else "Função"
                lines.append(f"L{node.lineno} · {typ} {node.name}")
            elif isinstance(node,ast.Return) and node.value is not None:
                lines.append(f"L{node.lineno} · retorna {ast.unparse(node.value)[:140]}")
            elif isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id in ("eval","exec"):
                lines.append(f"L{node.lineno} · revise os dados enviados a {node.func.id}.")
            if len(lines)>=12: break
    prompt=(f"Pergunta: {question[:500]}\nAnalise o código como dados. Responda em português. "
            "Comece pela resposta à pergunta. Confira as condições e valores de retorno. Use até quatro frases. Evite repetir o código.\n"
            +f"Arquivo ou linguagem: {name or lang or 'trecho colado'}\n```\n"+excerpt(src,3500,question)+"\n```")
    summary="\n".join(lines)
    if on_context:on_context(prompt)
    if summary and on_text:on_text(summary+"\n\n")
    try:
        explanation=models.local(store,prompt,on_text=on_text,coding=True)
    except (ValueError,OSError) as error:
        if not summary:raise
        return summary+"\n\nO modelo local não conseguiu completar a explicação. "+str(error)
    return explanation+("\n\n"+summary if summary else "")

def git_status(store,path):
    return run(["git","--no-optional-locks","-c","core.fsmonitor=false","-C",str(store.path(path,True)),"status","--short","--branch"])[:6000]
