"""Roteamento determinístico e verificação de autorização no executor."""
import importlib
import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from . import extensions, files, models, productivity as prod, system, search

@dataclass(frozen=True)
class Plan:
    tool: str
    arg: str = ""

# Correspondência integral evita que uma instrução dentro de um texto acione outra ferramenta.
FIXED={
    "clock":("hora","horas","horario","que horas sao","que horas sao agora","qual a hora","qual a hora agora","qual o horario","qual o horario agora","me diga as horas","me diga a hora","que hora e","hora atual","qual a hora atual"),
    "date":("data","qual a data de hoje","que dia e hoje","qual e a data de hoje","que dia da semana e hoje","data de hoje"),
    "panel":("abra","abrir","abra o painel","abrir painel","abra a bandeja"),
    "hide":("minimize","minimizar","esconda","esconder painel"),
    "cat_only":("apenas o mascote","so o mascote","somente o mascote","modo mascote"),
    "dock":("barra compacta","mostrar barra","voltar a barra"),
    "suspend":("suspender computador",),"reboot":("reiniciar computador",),"shutdown":("desligar computador",),
    "report":("gerar relatorio de seguranca",),
    "ram":("ram","quanto de memoria ram estou utilizando","uso de memoria","quanto de memoria estou usando"),
    "monitor":("monitor","recursos","monitorar computador"),"info":("sistema","diagnostico"),
    "steam":("abra a steam","abrir steam"),"editor":("abra meu editor de codigo","abrir editor"),
    "file_manager":("abra os arquivos","abrir arquivos"),"tasks":("tarefas","minhas tarefas","liste minhas tarefas","mostre minhas tarefas"),
    "memories":("memorias","minhas memorias"),"notes":("notas","minhas notas"),
    "audit":("analise a seguranca do meu computador","auditoria","auditar computador"),
    "connections":("verifique se existem conexoes suspeitas","conexoes","portas abertas"),
    "lab":("crie um laboratorio de seguranca","criar laboratorio"),
    "gamer_on":("prepare meu computador para jogar","ativar modo gamer"),
    "zomboid":("prepare meu computador para jogar project zomboid",),
    "gamer_off":("sair do modo gamer","desativar modo gamer"),"gamer_status":("estado gamer",),
    "silent":("fique em modo silencioso","modo silencioso"),"audible":("sair do modo silencioso",),
    "stop":("pare tudo que estiver executando","pare tudo","cancelar","pare","parar tudo","parar"),
    "screen":("o que esta aparecendo na minha tela","ler tela"),"undo":("desfazer organizacao",),
    "updates":("atualizacoes",),"lock":("bloquear tela",),"windows":("listar janelas",),
    "help":("ajuda","comandos"),"organize":("organize esta pasta",),
    "explain":("explique este codigo",),"type":("digite o seguinte texto",),
}
PREFIX={
    "scope":("registrar escopo",),"evidence":("registrar evidencia",),
    "type":("digite o seguinte texto","digite"),"organize":("organize a pasta","organizar pasta","organize esta pasta"),
    "explain":("explique este codigo","explique codigo"),"git":("git status",),
    "verify":("verificar laboratorio",),"calc":("calcule","calcular"),"task":("tarefa","crie a tarefa"),
    "remind":("lembre-me de","lembre-me","lembrete"),"timer":("temporizador",),"note":("nota","anote"),
    "remember":("memorize","lembre que"),"find_memory":("buscar memoria",),"done":("concluir tarefa",),
    "volume":("volume",),"remote":("nuvem",),"find":("buscar arquivo",),"new_file":("criar arquivo",),
    "read":("ler arquivo",),"url":("abrir site",),"routine":("rotina ao iniciar",),
}
INDEX={phrase:tool for tool,phrases in FIXED.items() for phrase in phrases}
MODULES={"report":"investigation","scope":"investigation","evidence":"investigation","audit":"security","connections":"security","lab":"security","verify":"security",
         "explain":"developer","snippet":"developer","git":"developer","gamer_on":"gamer","zomboid":"gamer","gamer_off":"gamer","gamer_status":"gamer"}
APPROVAL={"suspend":"suspender o computador","reboot":"reiniciar o computador","shutdown":"desligar o computador","report":"registrar dados de segurança em relatório local","organize":"organizar","undo":"organizar","type":"digitar","read":"ler","explain":"ler","git":"ler",
          "screen":"captura única de tela e OCR local","remote":"envio à nuvem","lock":"bloquear a sessão",
          "connections":"exibir endereços de conexões","audit":"ler dados de segurança locais","url":"abrir o endereço no navegador",
          "routine":"alterar rotina de inicialização","zomboid":"abrir o jogo pela Steam"}
PREAPPROVE={"organizar","digitar","ler"}
HELP="""Comandos locais
• abra a Steam · abra meu editor de código · RAM · monitor
• tarefa revisar projeto · concluir tarefa 1 · lembre-me de estudar amanhã às 9h30
• temporizador 5 minutos · nota reunião · memorize meu editor é o Xed
• calcule (12+8)/4 · organizar pasta CAMINHO · desfazer organização
• criar arquivo nome.txt | conteúdo · buscar arquivo nome · ler arquivo CAMINHO
• auditoria · conexões · criar laboratório · verificar laboratório PASTA
• explique código ARQUIVO · git status PASTA · prepare meu computador para jogar
• ler tela · digite: TEXTO · volume 50 · listar janelas · bloquear tela
• pesquise sobre ASSUNTO · me dê o link do GitHub
• abrir site https://… · modo silencioso · pare tudo
• rotina ao iniciar editor, tarefas · nuvem TEXTO
Uma pergunta livre usa a IA local."""

def norm(t):
    return "".join(c for c in unicodedata.normalize("NFD",t.lower()) if not unicodedata.combining(c))

def plan(store,request):
    if not isinstance(request,str) or not request.strip() or len(request)>12000: raise ValueError("Use uma mensagem de até 12.000 caracteres.")
    s=unicodedata.normalize("NFC",request.strip())
    s=re.sub(r"^(?:ei[\s,]+)?dk\b[\s,!:.-]*","",s,flags=re.I).strip()
    flat=norm(s)
    key=re.sub(r"^(?:por favor[, ]+|voce (?:pode|sabe) (?:me dizer )?)|[, ]+por favor$", "", flat.rstrip(".?! ").strip()).strip()
    if key in INDEX: return Plan(INDEX[key])
    if key in extensions.mapping(store): return Plan(extensions.mapping(store)[key])
    if re.fullmatch(r"quando eu ligar o computador,? abra meus programas de trabalho e mostre minhas tarefas do dia[.!]?",flat):
        return Plan("routine","editor, tarefas")
    for tool,prefixes in PREFIX.items():
        for prefix in prefixes:
            m=re.match(re.escape(prefix)+r"(?:\s*:\s*|\s+)",flat)
            if m:
                arg=s[m.end():].strip()
                if tool=="explain" and ("\n" in s or "`" in arg):
                    return Plan("snippet",s)
                return Plan(tool,arg)
    if "```" in s or ("\n" in s and re.match(r"^(?:expli(?:que|ca)|analis[ea]|revis[ea]|o que|como|por que|def |class |import |function |const |let |#include)",flat)):
        return Plan("snippet",s)
    term=search.query(s,flat)
    if term is not None: return Plan("search",term)
    if store.pref("cloud_chat") and not store.pref("offline") and not store.pref("gamer"):
        return Plan("remote",s)
    return Plan("local",s)

def confirmation(store,p):
    label=APPROVAL.get(p.tool)
    if not label or (label in PREAPPROVE and store.pref("grant_"+label)): return ""
    if p.tool=="remote":
        if store.pref("offline") or store.pref("gamer"): raise ValueError("Acesso remoto desativado. Ajuste Modelos ou saia do Modo Gamer.")
        return f"Enviar esta mensagem para {models.endpoint(store.pref('endpoint'))}, modelo {store.pref('remote_model')}? Pode haver cobrança.\n\n{p.arg}"
    return f"Autorizar {label} agora?"+("\n\n"+p.arg[:500] if p.arg else "")

class Consent(ValueError): pass

def execute(store,request,approved=False,history=(),on_text=None,on_context=None):
    p=plan(store,request)
    try:
        if reason:=confirmation(store,p):
            if not approved: raise Consent(reason)
        module=None
        if name:=MODULES.get(p.tool):
            if store.pref("disabled_"+name): raise ValueError("Módulo desativado em Módulos.")
            try: module=importlib.import_module(".modules."+name,__package__)
            except ModuleNotFoundError: raise ValueError("Instale o módulo "+name+".") from None
        result=perform(store,p,module,history,on_text,on_context)
    except Consent:
        store.activity(p.tool,"aguarda confirmação")
        raise
    except Exception:
        store.activity(p.tool,"falha")
        raise
    store.activity(p.tool,"concluído")
    return result

def perform(s,p,m,history=(),on_text=None,on_context=None):
    t,a=p.tool,p.arg
    if t in ("clock","date"):
        from .clockinfo import clock_text
        return clock_text(t)
    if t in ("panel","hide","cat_only","dock"):
        raise ValueError("Use este comando na interface do DK.")
    if t in ("reboot","shutdown","suspend"):
        from .power import request
        return request(t)
    if t=="report":return m.report(s)
    if t=="scope":return m.case(s,a)
    if t=="evidence":return m.evidence(s,a)
    if t=="search": return search.lookup(a,not s.pref("offline") and not s.pref("gamer"))
    if t=="help": return HELP
    if t=="stop": return "Solicitação de parada recebida."
    if t in ("ram","monitor","info","updates","screen"): return {"ram":system.memory,"monitor":system.monitor,"info":system.environment,"updates":system.updates,"screen":system.screen}[t]()
    if t in ("steam","editor","file_manager"): return system.open_app("arquivos" if t=="file_manager" else t)
    if t=="type": return system.type_text(a)
    if t=="windows":
        system.x11()
        return system.run(["wmctrl","-l"]) or "Nenhuma janela listada."
    if t=="lock":
        system.run(["xdg-screensaver","lock"])
        return "Bloqueio solicitado ao desktop."
    if t=="url":
        from urllib.parse import urlsplit
        u=urlsplit(a)
        if u.scheme not in ("https","http") or not u.hostname or u.username or u.password: raise ValueError("Use um endereço HTTP ou HTTPS sem credenciais.")
        system.run(["xdg-open",a])
        return "Endereço encaminhado ao navegador."
    if t=="volume": return system.volume(int(a.rstrip("%")))
    if t=="organize": return files.organize(s,a or str(s.folder))
    if t=="undo": return files.undo(s)
    if t=="find":
        if not a: raise ValueError("Indique parte do nome.")
        hits=[]
        for root in s.roots():
            if root.is_dir():
                hits.extend(str(x) for x in root.iterdir() if a.casefold() in x.name.casefold() and not x.is_symlink() and not x.name.startswith("."))
        return "\n".join(sorted(hits)[:100]) or "Nenhum nome encontrado no primeiro nível das pastas autorizadas."
    if t=="new_file":
        name,sep,body=a.partition("|")
        if not sep: raise ValueError("Use «criar arquivo nome.txt | conteúdo».")
        path=s.path(name.strip())
        with path.open("x",encoding="utf-8") as f: f.write(body.strip())
        return "Arquivo criado em "+str(path)
    if t=="read":
        path=s.path(a)
        if not path.is_file() or path.stat().st_size>64_000: raise ValueError("Selecione um arquivo de texto de até 64 kB.")
        return path.read_text()[:12000] or "Arquivo vazio."
    if t in ("silent","audible"):
        s.set("silent",t=="silent")
        return "Modo silencioso "+("ativo." if t=="silent" else "desativado.")
    if t=="calc": return prod.calc(a)
    if t in ("tasks","notes","memories","find_memory"):
        return prod.listing(s.items({"tasks":"tarefa","notes":"nota"}.get(t,"memória"),a))
    if t in ("task","note","remember"):
        kind={"task":"tarefa","note":"nota","remember":"memória"}[t]
        return f"{kind.capitalize()} #{s.add(kind,a)} salva."
    if t in ("remind","timer"):
        body,due=prod.remind("Temporizador em "+a if t=="timer" else a)
        return f"Lembrete #{s.add('tarefa',body,due)} agendado para {due.replace('T',' ')}."
    if t=="done":
        with s.db:
            n=s.db.execute("update items set done=1 where id=? and kind='tarefa' and done=0",(int(a.lstrip("#")),)).rowcount
        return "Tarefa concluída." if n else "Nenhuma tarefa pendente com esse número."
    if t=="routine":
        commands=[norm(k.strip()) for k in a.split(",")]
        if len(commands)>5 or not all(k in ("steam","editor","tarefas","ram","monitor") for k in commands):
            raise ValueError("Use até cinco ações entre steam, editor, tarefas, ram e monitor.")
        s.set("startup",commands)
        return "Rotina salva: "+", ".join(commands)+"."
    if t in ("gamer_on","gamer_off","zomboid"): return m.change(s,t!="gamer_off",t=="zomboid")
    if t=="gamer_status": return m.status()
    if t=="audit": return m.audit(s)
    if t=="connections": return m.connections()
    if t=="lab": return m.training(s)
    if t=="verify": return m.verify(s,a)
    if t=="explain":
        if not a: raise ValueError("Escolha um arquivo em Developer.")
        return m.explain(s,a,on_text,on_context)
    if t=="snippet": return m.snippet(s,a,on_text,on_context)
    if t=="git": return m.git_status(s,a)
    if t=="remote": return models.remote(s,a)
    if t=="local": return models.local(s,a,history,on_text)
    raise ValueError("Ferramenta desconhecida.")
