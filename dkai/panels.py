"""Conteúdo e controles dos painéis do desktop."""
import importlib.util
import json
import os
import sys
from pathlib import Path
from gi.repository import Gtk, GLib, Pango
from . import core,extensions,models,productivity
from .desktop import Cat,STATES,box,button,css,label,pack
from .state import now

def autostart_path():
    return Path(os.getenv("XDG_CONFIG_HOME") or Path.home()/".config")/"autostart"/"br.dkai.Desktop.desktop"

def set_autostart(on):
    import shutil
    from .mascot import ASSETS
    path=autostart_path()
    if not on:
        path.unlink(missing_ok=True);return
    executable=shutil.which("dk-ai") or str(Path.home()/".local/bin/dk-ai")
    if not Path(executable).is_file():raise ValueError("Instale o DK antes de ativar o login automático.")
    if any(c in executable for c in ('"','\n','\r','%','\\','$','\x60')):raise ValueError("Caminho de instalação incompatível.")
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text('[Desktop Entry]\nType=Application\nName=DK AI\nExec="'+executable+'" --background\nTerminal=false\nX-GNOME-Autostart-enabled=true\n')

def render(ui,page):
    s=ui.s
    def card(title="",body=""):
        pane=css(box(),"card");pack(ui.view,pane)
        if title:pack(pane,label(title,"heading"))
        if body:pack(pane,label(body,"muted"))
        return pane
    def btn(p,text,fn,primary=False):
        return pack(p,button(text,lambda:ui.call(fn),primary))
    def action(p,title,text):btn(p,title,lambda:ui.submit(text))
    def row(p):
        return pack(p,box(False,6))
    def toggle(p,title,key,cb=None,initial=None):
        b=Gtk.CheckButton.new_with_label(title)
        b.set_active(bool(s.pref(key)) if initial is None else initial)
        def flip(w):
            val=w.get_active()
            try:
                if cb:cb(val)
                if key:s.set(key,val)
            except Exception as e:ui.notice(str(e))
        b.connect("toggled",flip);pack(p,b)
    def edit(p,title,key,secret=False):
        def change():
            v=ui.ask(title,"" if secret else str(s.pref(key)),secret)
            if v is None:return
            if key=="endpoint":v=models.endpoint(v)
            if key=="wake" and not v.strip():raise ValueError("Informe uma palavra de ativação.")
            if secret:
                if not models.secret(s.pref("endpoint"),v):raise ValueError("O chaveiro não confirmou a alteração.")
            else:s.set(key,v.strip())
            ui.show(page)
        btn(p,title if secret else f"{title} · {s.pref(key) or 'definir'}",change)
    def select(p,title,values,value,fn):
        line=row(p);pack(line,label(title,"muted"),True)
        cb=Gtk.ComboBoxText()
        for v in values:cb.append_text(v)
        if value in values:cb.set_active(values.index(value))
        cb.connect("changed",lambda w:ui.call(lambda:fn(w.get_active_text())));pack(line,cb)
    def scale(p,title,key,lo,hi):
        line=row(p);pack(line,label(title,"muted"))
        w=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,lo,hi,1);w.set_digits(0);w.set_value(s.pref(key))
        w.connect("value-changed",lambda x:s.set(key,int(x.get_value())));pack(line,w,True)
    def command_pick(prefix,folder=False):
        p=ui.pick("Selecione "+("uma pasta" if folder else "um arquivo"),folder)
        if p:ui.submit(prefix+" "+p)
    if page=="Configurações":
        tabs=css(row(ui.view),"tabs")
        def choose(name):
            ui.settings_tab=name;ui.show("Configurações")
        for name in ("Geral","Mascote","Áudio","Modelos","Ferramentas"):
            tab=btn(tabs,name,lambda n=name:choose(n))
            if name==ui.settings_tab:css(tab,"selected")
        page=ui.settings_tab
    if page=="Início" or (page=="Conversas" and not ui.chat):
        hero=box(gap=10);hero.set_halign(Gtk.Align.CENTER);hero.set_valign(Gtk.Align.CENTER)
        pack(ui.view,hero,True)
        cat=Cat(140);pack(hero,cat);ui.cats.append(cat)
        name=label("DK AI","wordmark");name.set_xalign(.5);pack(hero,name)
    elif page=="Conversas":
        if len(ui.chat)>ui.visible_messages:
            def earlier():
                adj=ui.scroller.get_vadjustment()
                from_end=adj.get_upper()-adj.get_value()
                ui.visible_messages+=40;ui.show("Conversas")
                GLib.idle_add(lambda:adj.set_value(max(0,adj.get_upper()-from_end)))
            btn(ui.view,"Mensagens anteriores",earlier)
        for who,message in ui.chat[-ui.visible_messages:]:
            p=css(box(gap=5),"message" if who=="DK" else "message-user");pack(ui.view,p)
            pack(p,label(who,"section-title"))
            body=label(message);body.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            if who=="DK":
                rendered=[]
                for line in message.split("\n"):
                    escaped=GLib.markup_escape_text(line)
                    if core.search.safe_url(line):escaped=f'<a href="{escaped}">{escaped}</a>'
                    rendered.append(escaped)
                body.set_markup("\n".join(rendered))
            body.set_selectable(True);pack(p,body)
    elif page=="Mascote":
        p=card("Seu companheiro");cat=Cat(168);pack(p,cat);ui.cats.append(cat)
        select(p,"Expressão",list(STATES),ui.last_state,lambda v:setattr(ui,"last_state",v))
        toggle(p,"Animar o mascote","animations")
        toggle(p,"Manter sobre as janelas","above",lambda v:ui.floating and ui.floating.set_keep_above(v))
        scale(p,"Tamanho ao abrir", "size",80,260)
        line=row(p);btn(line,"Mostrar / esconder mascote",ui.pet);btn(line,"Conversa rápida",ui.quick)
    elif page=="Computador":
        p=card("Recursos do computador");pack(p,label(__import__("dkai.system",fromlist=["memory"]).memory()))
        line=row(p);action(line,"Medir recursos","monitor");action(line,"Diagnóstico","sistema");action(line,"Listar janelas","listar janelas")
        p=card("Desktop");line=row(p);action(line,"Abrir arquivos","abrir arquivos");action(line,"Ler tela","ler tela");action(line,"Bloquear","bloquear tela")
        action(p,"Digitar em um editor","digite o seguinte texto")
    elif page=="Segurança":
        p=card("Auditoria defensiva","Coleta pontual dos processos, permissões e sockets visíveis ao usuário.")
        action(p,"Analisar este computador","auditoria");action(p,"Revisar conexões","conexões")
        p=card("Exercício de integridade","Compare uma amostra de texto com sua assinatura SHA-256.")
        action(p,"Criar laboratório local","criar laboratório");btn(p,"Verificar um exercício",lambda:command_pick("verificar laboratório",True))
        if importlib.util.find_spec("dkai.modules.investigation"):
            p=card("Investigação e escopo")
            btn(p,"Registrar escopo",lambda:compose(ui,"registrar escopo "));btn(p,"Anotar evidência",lambda:compose(ui,"registrar evidência "))
            action(p,"Exportar relatório local","gerar relatório de segurança")
    elif page=="Developer":
        p=card("Revisão de código","Cole um trecho e faça sua pergunta, ou selecione um arquivo de uma pasta autorizada. A análise usa o modelo local.")
        btn(p,"Colar código",ui.code_dialog);btn(p,"Selecionar código",lambda:command_pick("explique código"));btn(p,"Consultar repositório Git",lambda:command_pick("git status",True))
        action(p,"Abrir editor de código","abrir editor")
    elif page=="Gamer":
        p=card("Modo Gamer","Ativo" if s.pref("gamer") else "Desativado")
        action(p,"Preparar para jogar","prepare meu computador para jogar");action(p,"Abrir Project Zomboid","prepare meu computador para jogar Project Zomboid")
        action(p,"Ver recursos e integrações","estado gamer");action(p,"Restaurar preferências","sair do modo gamer")
    elif page=="Automações":
        p=card("Ao abrir o DK",", ".join(s.pref("startup") or []) or "Nenhuma rotina salva.")
        btn(p,"Editar ações",lambda:compose(ui,"rotina ao iniciar "+", ".join(s.pref("startup") or ["editor","tarefas"])))
        btn(p,"Limpar rotina",lambda:(s.set("startup",[]),ui.show(page)))
        p=card("Arquivos");btn(p,"Organizar pasta",lambda:command_pick("organizar pasta",True));action(p,"Desfazer organização","desfazer organização")
    elif page in ("Tarefas e agenda","Memória"):
        kind="tarefa" if page=="Tarefas e agenda" else "memória"
        p=card("Agenda local" if kind=="tarefa" else "Memórias e notas")
        line=row(p);btn(line,"Novo item",lambda:compose(ui,"tarefa " if kind=="tarefa" else "memorize "))
        if kind=="tarefa":btn(line,"Novo lembrete",lambda:compose(ui,"lembre-me de "))
        else:btn(line,"Nova nota",lambda:compose(ui,"nota "))
        search=Gtk.SearchEntry();search.set_placeholder_text("Pesquisar itens…");pack(p,search)
        items=box();pack(ui.view,items)
        def fill(*_):
            for w in items.get_children():w.destroy()
            rows=[r for k in ([kind] if kind=="tarefa" else ["memória","nota","transcrição"]) for r in s.items(k,search.get_text())]
            if not rows:pack(items,label("Nenhum item encontrado.","muted"))
            for r in rows[:100]:
                group=css(box(),"card");pack(items,group);pack(group,label(r["body"]))
                pack(group,label(f"#{r['id']} · {r['kind']}"+(" · concluída" if r["done"] else "")+(" · "+r["due"].replace("T"," ") if r["due"] else ""),"muted"))
                line=row(group)
                if kind=="tarefa" and not r["done"]:action(line,"Concluir",f"concluir tarefa {r['id']}")
                def edit_item(r=r):
                    v=ui.ask("Editar texto",r["body"])
                    if v and v.strip():
                        with s.db:s.db.execute("update items set body=? where id=?",(v.strip()[:12000],r["id"]))
                        fill()
                def delete(r=r):
                    if ui.confirm("Excluir este item?\n"+r["body"][:300]):
                        with s.db:s.db.execute("delete from items where id=?",(r["id"],))
                        fill()
                btn(line,"Editar",edit_item);btn(line,"Excluir",delete)
            items.show_all()
        search.connect("search-changed",fill);fill()
        def export():
            target=ui.pick("Exportar itens como JSON",save=True)
            if target:
                records=[dict(r) for k in ([kind] if kind=="tarefa" else ["memória","nota","transcrição"]) for r in s.db.execute("select * from items where kind=?",(k,))]
                Path(target).write_text(json.dumps(records,ensure_ascii=False,indent=2))
        btn(line,"Exportar",export)
    elif page=="Modelos":
        p=card("Inteligência local","A conversa usa o modelo geral. Perguntas sobre programação usam o Qwen Coder quando instalado.")
        select(p,"Motor",["local","ollama"],s.pref("provider"),lambda v:s.set("provider",v))
        edit(p,"Modelo Ollama","model")
        p=card("Provedor remoto","Use «nuvem» antes da mensagem para revisar o destino e autorizar o envio.")
        toggle(p,"Modo offline (pausa pesquisa e IA remota)","offline")
        toggle(p,"Usar este provedor para perguntas livres (com confirmação)","cloud_chat")
        select(p,"Preencher endereço",list(models.SOURCES),"",lambda v:(s.set("endpoint",models.SOURCES[v]),ui.show(page)))
        edit(p,"Endpoint compatível com OpenAI","endpoint");edit(p,"Modelo remoto","remote_model");edit(p,"Chave no chaveiro","api_key",True)
    elif page=="Permissões":
        p=card("Pastas autorizadas")
        def add():
            path=ui.pick("Autorizar pasta",True)
            if path:s.permit(path);ui.show(page)
        btn(p,"Adicionar pasta",add)
        for root in s.roots():
            line=row(p);pack(line,label(str(root),"muted"),True)
            if root!=s.folder:
                def revoke(path=str(root)):
                    with s.db:s.db.execute("delete from roots where path=?",(path,))
                    ui.show(page)
                btn(line,"Revogar",revoke)
        p=card("Autonomia por categoria","Desmarque uma categoria para voltar a confirmar cada ação.")
        for key in sorted(core.PREAPPROVE):toggle(p,"Autorizar "+key,"grant_"+key)
    elif page=="Atividade":
        p=card("Atividades recentes","O registro guarda horário, ferramenta e resultado.")
        for r in s.db.execute("select * from log order by id desc limit 60"):
            pack(p,label(f"{r['stamp'].replace('T',' ')}   ·   {r['tool']}   ·   {r['status']}","muted"))
    elif page=="Geral":
        p=card("Aparência e interação");edit(p,"Seu nome","name");edit(p,"Tom das respostas","tone")
        select(p,"Tema",["claro","escuro"],s.pref("theme"),lambda v:(s.set("theme",v),ui.theme()))
        toggle(p,"Abrir no login",None,set_autostart,autostart_path().is_file())
        toggle(p,"Mostrar lembretes","notify")
    elif page=="Áudio":
        p=card("Voz local","Ctrl + Espaço inicia o microfone nesta janela. Esc interrompe a escuta, a fala e o trabalho ativo.")
        select(p,"Voz",["Faber","eSpeak NG"],s.pref("voice"),lambda v:s.set("voice",v))
        toggle(p,"Ler respostas em voz alta","tts");toggle(p,"Modo silencioso","silent");toggle(p,"Salvar transcrições","transcripts")
        scale(p,"Velocidade","speed",-80,80);scale(p,"Volume da fala","volume",0,100);edit(p,"Palavra de ativação","wake")
        toggle(p,"Ativar escuta de comandos ao abrir o DK","wake_start")
        line=row(p);btn(line,"Escutar ativação",lambda:ui.listen(True));btn(line,"Conversa contínua",lambda:ui.listen(False,True))
    elif page=="Ferramentas":
        p=card("Ferramentas")
        for name in ("Computador","Developer","Tarefas e agenda","Memória","Automações","Permissões","Atividade","Atualizações","Módulos"):
            btn(p,name,lambda n=name:ui.show(n))
    elif page=="Atualizações":
        p=card("Atualizações disponíveis","Consulta o índice APT já presente neste computador.")
        action(p,"Consultar pacotes","atualizações")
    elif page=="Módulos":
        p=card("Módulos instalados")
        for key,title in [("developer","Developer"),("gamer","Gamer"),("security","Segurança"),("investigation","Investigação")]:
            if importlib.util.find_spec("dkai.modules."+key):
                toggle(p,title,None,lambda v,k=key:s.set("disabled_"+k,not v),not s.pref("disabled_"+key))
            else:pack(p,label(title+" · pacote ausente","muted"))
        p=card("Extensões locais")
        def load():
            path=ui.pick("Manifesto JSON")
            if path:extensions.install(s,path);ui.show(page)
        btn(p,"Instalar manifesto",load)
        for r in s.db.execute("select * from extensions order by name"):
            d=json.loads(r["manifest"])
            def activate(v,k=r["name"]):
                with s.db:s.db.execute("update extensions set active=? where name=?",(v,k))
            toggle(p,d["name"]+" · "+d["description"],None,activate,bool(r["active"]))

def compose(ui,prefix):
    ui.input.set_text(prefix);ui.input.grab_focus();ui.input.set_position(-1)
