"""Interface nativa GTK 3. O trabalho demorado roda fora do processo gráfico."""
import json
import importlib.util
import re
import os
import signal
import subprocess
import sys
import threading
from queue import Queue
from collections import deque
from . import voice_config,brain
from .spoken import sentences
import gi
gi.require_version("Gtk","3.0")
gi.require_version("Gdk","3.0")
from gi.repository import Gtk,Gdk,Gio,GLib,Pango
from . import core,models,productivity
from .mascot import ASSETS,Cat
from .state import Store
from .navigation import Conversation,Sidebar,action,app_fonts

PAGES=[
 ("Início","go-home-symbolic"),("Conversas","mail-message-new-symbolic"),("Mascote","face-smile-symbolic"),
 ("Computador","computer-symbolic"),("Segurança","security-high-symbolic"),("Developer","utilities-terminal-symbolic"),
 ("Gamer","applications-games-symbolic"),("Automações","system-run-symbolic"),("Tarefas e agenda","view-list-symbolic"),
 ("Memória","document-save-symbolic"),("Modelos","preferences-system-symbolic"),("Permissões","changes-prevent-symbolic"),
 ("Atividade","document-open-recent-symbolic"),("Configurações","emblem-system-symbolic"),
 ("Atualizações","software-update-available-symbolic"),("Módulos","application-x-addon-symbolic")]
def css(widget,*names):
    for name in names: widget.get_style_context().add_class(name)
    return widget
def box(vertical=True, gap=8):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,spacing=gap)
def label(text,style=None):
    w=Gtk.Label(label=str(text),xalign=0)
    w.set_line_wrap(True); w.set_selectable(False)
    if style: css(w,style)
    return w
def pack(parent,child,expand=False):
    parent.pack_start(child,expand,expand,0)
    return child
def button(text,callback,primary=False):
    b=css(Gtk.Button.new_with_label(text),"action")
    if primary: css(b,"primary")
    b.connect("clicked",lambda btn:callback())
    return b
def scroll(child):
    w=Gtk.ScrolledWindow()
    w.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
    w.add(child)
    return w
def icon(name):
    return Gtk.Image.new_from_icon_name(name,Gtk.IconSize.MENU)
def once(fn,*args):
    def cb():
        fn(*args)
        return False
    return cb

class Desktop:
    def __init__(self,app,background=False):
        self.app=app
        self.s=Store()
        from .local_session import LocalSession
        self.engine=LocalSession();self.engine_timer=None;self.typing_timer=None
        self.jobs={}; self.timers={}; self.queue=[]; self.cats=[]; self.floating=None
        self.compact=None; self.tray=None; self.mic_mode=None; self.closing=False
        self.view_mode="dock"; self.strip=None; self.progress_label=None
        self.partial="";self.voice_buffer="";self.speech_feed=None
        self.dialogues={};self.shortcut=Gtk.accelerator_parse(voice_config.settings()["entrada"]["atalho"])
        self.conversation=Conversation()
        self.threads=[Conversation(r["id"],r["title"],loaded=False) for r in self.s.chats()]
        self.job_chat=None;self.job_save=False;self.from_mic=False;self.visible_messages=40
        self.settings_tab="Geral"
        self.local_request=None;self.active_tool=None;self.voice_search=False;self.coding_chat=False
        self.last_state="sentar"; self.page="Início"
        app_fonts()
        self.win=Gtk.ApplicationWindow(application=app,title="DK AI")
        self.win.set_default_size(940,650); self.win.set_icon_from_file(str(ASSETS/"dk-ai.svg"))
        self.win.connect("delete-event",self.on_delete)
        self.win.connect("key-press-event",self.key)
        style=Gtk.CssProvider(); style.load_from_path(str(ASSETS/"style.css"))
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),style,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        shell=box(False,0); self.win.add(shell)
        self.sidebar=Sidebar(self,shell)
        main=css(box(gap=0),"page");pack(shell,main,True)
        bar=css(box(False,8),"topbar");pack(main,bar)
        self.heading=label("Nova conversa","title");self.heading.set_ellipsize(Pango.EllipsizeMode.END)
        self.heading.set_line_wrap(False);self.heading.set_max_width_chars(32)
        pack(bar,self.heading,True)
        self.indicator=label("Microfone desligado","muted");pack(bar,self.indicator)
        self.header_stop=action("media-playback-stop-symbolic","Parar tudo",self.stop)
        pack(bar,self.header_stop);self.header_stop.get_child().show_all();self.header_stop.set_no_show_all(True)
        pack(bar,action("face-smile-symbolic","Só o mascote",lambda:self.switch_view("cat_only")))
        pack(bar,action("go-top-symbolic","Recolher para a barra",lambda:self.switch_view("dock")))
        self.view=css(box(gap=12),"content");self.scroller=scroll(self.view);pack(main,self.scroller,True)
        self.composer=css(box(gap=8),"composer");pack(main,self.composer)
        self.input=Gtk.Entry();self.input.get_accessible().set_name("Mensagem")
        self.input.set_max_length(12000);self.input.connect("activate",lambda e:self.enter())
        field=Gtk.Overlay();field.add(self.input);pack(self.composer,field)
        hint=label("Escreva uma mensagem…","input-hint");hint.set_margin_start(6)
        hint.set_halign(Gtk.Align.START);field.add_overlay(hint);field.set_overlay_pass_through(hint,True)
        hint.set_no_show_all(True);hint.show()
        self.input.connect("changed",lambda entry:hint.set_visible(not entry.get_text()))
        tools=box(False,4);pack(self.composer,tools)
        self.input.connect("changed",self.typing)
        if importlib.util.find_spec("dkai.modules.developer"):
            pack(tools,action("utilities-terminal-symbolic","Código",self.code_dialog,"composer-tool",True))
            self.input.connect("paste-clipboard",self.paste_code)
        pack(tools,action("audio-input-microphone-symbolic","Falar",lambda:self.listen(False),"composer-tool",True))
        pack(tools,action("system-search-symbolic","Pesquisar por voz",lambda:self.listen(search=True)))
        pack(tools,action("media-playback-stop-symbolic","Parar tudo",self.stop))
        send=action("go-up-symbolic","Enviar",self.enter,"send",True)
        tools.pack_end(send,False,False,0)
        self.composer.show_all();self.composer.set_no_show_all(True)
        self.setup_tray();self.build_strip();self.theme();self.show("Início")
        self.switch_view("dock")
        self.tick_id=GLib.timeout_add(300,self.animate)
        self.due_id=GLib.timeout_add_seconds(5,self.reminders)
        if self.s.pref("wake_start") and not self.s.pref("gamer"):self.listen(True)
        startup=self.s.pref("startup") or []
        self.queue=[{"editor":"abrir editor","steam":"abrir steam"}.get(x,x) for x in startup]
        if self.queue: GLib.idle_add(once(self.next_job))

    def setup_tray(self):
        try:
            gi.require_version("AyatanaAppIndicator3","0.1")
            from gi.repository import AyatanaAppIndicator3 as A
            ind=A.Indicator.new("br-dkai","dk-ai",A.IndicatorCategory.APPLICATION_STATUS)
            ind.set_icon_full(str(ASSETS/"dk-ai.svg"),"DK AI")
            menu=Gtk.Menu()
            for title,fn in [("Abrir DK AI",self.present),("Conversa rápida",self.quick),("Parar tudo",self.stop),("Sair",self.quit)]:
                m=Gtk.MenuItem(label=title); m.connect("activate",lambda _,f=fn:f()); menu.append(m)
            menu.show_all(); ind.set_menu(menu); ind.set_status(A.IndicatorStatus.ACTIVE)
            # Só ocultar no login se há um host para o indicador.
            bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
            owner=bus.call_sync("org.freedesktop.DBus","/org/freedesktop/DBus","org.freedesktop.DBus","NameHasOwner",
                GLib.Variant("(s)",("org.kde.StatusNotifierWatcher",)),None,0,1000,None).unpack()[0]
            if owner: self.tray=ind
            self.indicator_object=ind
        except (ValueError,ImportError,GLib.Error): pass

    def on_delete(self,*_):
        self.quit()
        return True
    def build_strip(self):
        self.strip=Gtk.Window(title="DK AI · Barra")
        self.strip.set_application(self.app)
        self.strip.set_decorated(False)
        self.strip.set_resizable(False)
        self.strip.set_keep_above(True)
        self.strip.set_skip_taskbar_hint(True)
        self.strip.connect("delete-event",lambda *_:(self.switch_view("hide"),True)[1])
        self.strip.connect("key-press-event",self.key)
        bar=css(box(False,5),"dock"); self.strip.add(bar)
        badge=Gtk.Button(); badge.add(Cat(36)); badge.set_tooltip_text("Abrir painel completo")
        badge.connect("clicked",lambda *_:self.present());pack(bar,css(badge,"dock-button"))
        self.strip_status=label("DK AI","dock-title")
        pack(bar,self.strip_status)
        for title,desc,fn in [("Abrir","Abrir painel completo",self.present),
                               ("Falar","Ouvir uma pergunta até você fazer uma pausa",lambda:self.listen(False)),
                               ("Pesquisar","Fale o assunto para pesquisar na web",lambda:self.listen(search=True)),
                               ("Ei DK","Ligar ou desligar a escuta por ativação",lambda:self.listen(True)),
                               ("Parar","Interromper tarefas, voz e escuta",self.stop),
                               ("−","Minimizar",lambda:self.switch_view("hide"))]:
            b=button(title,fn);css(b,"dock-button");b.set_tooltip_text(desc);pack(bar,b)
        self.strip.show_all();self.strip.hide()

    def top_center(self,window):
        display=window.get_display()
        monitor=display.get_primary_monitor() or display.get_monitor(0)
        if monitor:
            area=monitor.get_workarea()
            width=window.get_size()[0]
            window.move(area.x+max(0,(area.width-width)//2),area.y+8)

    def switch_view(self,mode):
        self.view_mode=mode
        if self.compact:self.compact.hide()
        if mode!="cat_only" and self.floating:self.floating.hide()
        if mode=="panel":
            self.strip.hide();self.win.deiconify();self.win.show_all()
            self.top_center(self.win);self.win.present();self.input.grab_focus()
        elif mode=="dock":
            self.win.hide();self.strip.show_all();self.top_center(self.strip)
        elif mode=="cat_only":
            self.win.hide();self.strip.hide()
            if not self.floating:self.pet()
            self.floating.show_all();self.floating.deiconify();self.top_center(self.floating)
        else:
            self.strip.hide()
            if self.tray:self.win.hide()
            else:
                self.win.show();self.win.iconify()

    def present(self):
        self.switch_view("panel")
    def key(self,win,event):
        if event.keyval==Gdk.KEY_Escape: self.stop(); return True
        if event.keyval==self.shortcut[0] and event.state & Gtk.accelerator_get_default_mod_mask()==self.shortcut[1]:
            self.listen(False); return True
        return False
    def theme(self):
        dark=self.s.pref("theme")=="escuro"
        for window in (self.win,self.strip,self.floating,self.compact):
            if window:
                ctx=window.get_style_context()
                (ctx.add_class if dark else ctx.remove_class)("dark")
        Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme",dark)
    def dialog_theme(self,dialog):
        if self.s.pref("theme")=="escuro":css(dialog,"dark")
        return dialog

    def enter(self):
        v=self.input.get_text().strip()
        if v:
            self.input.set_text("");self.submit(v)
    def typing(self,entry):
        if not entry.get_text().strip() and self.typing_timer:
            GLib.source_remove(self.typing_timer)
            self.typing_timer=None
        if len(entry.get_text().strip())>=5 and not self.typing_timer and "execute" not in self.jobs:
            self.typing_timer=GLib.timeout_add(350,self.warm_input)

    def prepare_model(self,coding):
        if self.s.pref("gamer") or self.s.pref("provider")=="ollama":return None
        base=models.assets(self.s)
        return self.engine.prepare(base,models.model_file(base,coding))

    def warm_input(self):
        self.typing_timer=None
        text=self.input.get_text().strip()
        if text and "execute" not in self.jobs:
            tool=core.plan(self.s,text).tool
            if tool=="snippet":self.warm_model(True)
        return False

    def warm_model(self,coding):
        if "execute" not in self.jobs and self.prepare_model(coding):
            if self.engine_timer:GLib.source_remove(self.engine_timer)
            self.engine_timer=GLib.timeout_add_seconds(180,self.release_idle)

    def paste_code(self,entry):
        clip=Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        text=clip.wait_for_text()
        if text and text.strip() and "\n" in text and core.plan(self.s,text[:12000]).tool=="snippet":
            entry.stop_emission_by_name("paste-clipboard")
            self.code_dialog(text,entry.get_text())

    def code_dialog(self,initial="",prompt=""):
        self.warm_model(True)
        d=Gtk.Dialog(title="Perguntar sobre código",transient_for=self.win,modal=True)
        self.dialog_theme(d)
        d.add_button("Cancelar",Gtk.ResponseType.CANCEL)
        d.add_button("Analisar",Gtk.ResponseType.OK)
        d.set_default_size(620,420)
        content=d.get_content_area();content.set_border_width(12);content.set_spacing(8)
        question=Gtk.Entry();question.set_placeholder_text("O que você quer entender neste código?")
        question.set_text(prompt)
        pack(content,question)
        pack(content,label("Cole o código abaixo"))
        editor=Gtk.TextView();editor.set_monospace(True)
        area=Gtk.ScrolledWindow();area.add(editor);pack(content,area,True)
        editor.get_buffer().set_text(initial)
        d.show_all();editor.grab_focus()
        if d.run()==Gtk.ResponseType.OK:
            buf=editor.get_buffer();source=buf.get_text(*buf.get_bounds(),True)
            ask=question.get_text().strip() or "O que esse código faz?"
            d.destroy()
            if not source.strip():return
            self.submit(ask+"\n"+(source if source.lstrip().startswith("```") else "```\n"+source+"\n```"))
        else:d.destroy()

    def ask(self,title,initial="",secret=False):
        d=Gtk.Dialog(title=title,transient_for=self.win,modal=True)
        self.dialog_theme(d)
        d.add_button("Cancelar",Gtk.ResponseType.CANCEL); d.add_button("Salvar",Gtk.ResponseType.OK)
        e=Gtk.Entry(text=initial);e.set_visibility(not secret);e.set_width_chars(42);e.set_activates_default(True)
        d.set_default_response(Gtk.ResponseType.OK);d.get_content_area().set_border_width(12);d.get_content_area().add(e)
        d.show_all(); result=e.get_text() if d.run()==Gtk.ResponseType.OK else None; d.destroy()
        return result
    def confirm(self,text):
        d=Gtk.MessageDialog(transient_for=self.win,modal=True,message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.CANCEL,text="Permitir esta ação?")
        self.dialog_theme(d)
        d.format_secondary_text(text);d.add_button("Parar tudo",101);d.add_button("Autorizar uma vez",Gtk.ResponseType.OK)
        answer=d.run(); d.destroy()
        if answer==101:self.stop()
        return answer==Gtk.ResponseType.OK
    def pick(self,title,folder=False,save=False):
        action=Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.SELECT_FOLDER if folder else Gtk.FileChooserAction.OPEN
        d=Gtk.FileChooserDialog(title=title,transient_for=self.win,action=action)
        self.dialog_theme(d)
        d.add_button("Cancelar",Gtk.ResponseType.CANCEL); d.add_button("Selecionar",Gtk.ResponseType.OK)
        if save: d.set_do_overwrite_confirmation(True)
        p=d.get_filename() if d.run()==Gtk.ResponseType.OK else None
        d.destroy()
        return p
    @property
    def chat(self):
        return self.conversation.messages

    @property
    def local_history(self):
        return self.conversation.context

    def new_chat(self):
        self.select_chat(Conversation())

    def select_chat(self,thread):
        if not thread.loaded:
            thread.messages=self.s.messages(thread.id)
            thread.context=[{"role":"user" if who=="Você" else "assistant","content":body}
                            for who,body in thread.messages if who in ("DK","Você")][-4:]
            thread.loaded=True
        self.conversation.draft=self.input.get_text()
        self.conversation=thread;self.visible_messages=40
        self.input.set_text(thread.draft);self.input.set_position(-1)
        self.show("Conversas" if thread.messages else "Início")
        self.input.grab_focus()

    def notice(self,text,thread=None,save=None):
        thread=thread or self.conversation
        self.append("DK",str(text),thread,save)
        if thread is self.conversation:self.show("Conversas")

    def append(self,who,content,thread=None,save=None):
        thread=thread or self.conversation
        if save is None:save=not self.from_mic or self.s.pref("transcripts")
        title=" ".join(content.split())[:52] if who=="Você" else "Conversa"
        if save:
            # Um pedido falado privado nunca vira título de uma conversa salva depois.
            if thread.id is None:thread.title=title
            thread.id=self.s.save_message(thread.id,thread.title,who,content)
        if not thread.title:thread.title=title if save else "Conversa por voz"
        thread.messages.append((who,content))
        if thread in self.threads:self.threads.remove(thread)
        self.threads.insert(0,thread);self.sidebar.refresh()

    def call(self,fn):
        try: fn()
        except Exception as e:self.notice(str(e) or type(e).__name__)
    def start(self,kind,payload,timeout,chat_socket=None,feed=None):
        python=voice_config.interpreter() if kind in ("listen","speak") else sys.executable
        p=subprocess.Popen([python,"-m","dkai.worker"],cwd=ASSETS.parent.parent,stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,start_new_session=True,
            env={**os.environ,**({"DKAI_CHAT_SOCKET":chat_socket} if chat_socket else {})})
        self.jobs[kind]=p
        def write():
            try:
                with p.stdin:
                    p.stdin.write(json.dumps(payload)+"\n");p.stdin.flush()
                    if feed is not None:
                        for phrase in iter(feed.get,None):
                            p.stdin.write(json.dumps(phrase)+"\n");p.stdin.flush()
            except (BrokenPipeError,ValueError):pass
        threading.Thread(target=write,daemon=True).start()
        def read():
            try:
                for line in p.stdout:
                    try: obj=json.loads(line)
                    except ValueError: continue
                    GLib.idle_add(once(self.event,kind,p,obj))
            except BrokenPipeError:
                pass
            finally:
                p.stdout.close(); code=p.wait()
                GLib.idle_add(once(self.finished,kind,p,code))
        threading.Thread(target=read,daemon=True).start()
        if timeout:self.timers[kind]=GLib.timeout_add_seconds(timeout,once(self.expired,kind,p))
    def expired(self,kind,p):
        if self.jobs.get(kind) is p:
            self.timers.pop(kind,None);self.kill(kind)
            if kind=="execute":self.close_speech();self.unload()
            self.notice("O trabalho excedeu o limite de tempo.")
    def kill(self,kind):
        if kind=="speak" and self.speech_feed is not None:
            self.speech_feed.put(None);self.speech_feed=None
        if timer:=self.timers.pop(kind,None):GLib.source_remove(timer)
        p=self.jobs.pop(kind,None)
        if p:
            try:os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError:pass
        if kind=="listen":
            self.mic_mode=None;self.indicator.set_text("Microfone desligado");self.strip_status.set_text("DK AI")
    def unload(self):
        if self.typing_timer:
            GLib.source_remove(self.typing_timer)
            self.typing_timer=None
        if self.engine_timer:
            GLib.source_remove(self.engine_timer)
            self.engine_timer=None
        self.engine.close()

    def release_idle(self):
        self.engine_timer=None
        self.engine.close()
        return False

    def stop(self):
        self.queue.clear();self.voice_buffer=""
        self.partial="";self.local_request=None;self.progress_label=None;self.active_tool=None
        active=bool(self.jobs)
        for k in list(self.jobs):self.kill(k)
        self.unload()
        self.last_state="sentar"; self.s.activity("parada","concluído")
        self.strip_status.set_text("Parado");self.indicator.set_text("Parado · microfone desligado")
        self.notice("Trabalhos do DK interrompidos." if active else "Nenhum trabalho do DK em execução.")
    def submit(self,request):
        self.call(lambda:self._submit(request))
    def _submit(self,request):
        p=core.plan(self.s,request)
        if p.tool=="stop": self.stop(); return
        if p.tool in ("panel","dock","cat_only","hide"):
            self.switch_view(p.tool);return
        if self.view_mode!="panel":
            self.present()
        if p.tool in ("clock","date","ram","calc") or (p.tool=="search" and core.search.known_site(p.arg)):
            self.kill("speak")
            self.append("Você",request)
            answer=core.execute(self.s,request)
            self.notice(answer);self.say_answer(answer,p.tool)
            return
        if p.tool in ("silent","gamer_on","zomboid","gamer_off"):
            self.kill("speak")
            if p.tool in ("gamer_on","zomboid"):
                self.kill("execute");self.kill("listen");self.queue.clear();self.unload()
        if "execute" in self.jobs:
            self.indicator.set_text("Pedido em andamento · Esc para parar");return
        if p.tool in ("explain","type") and not p.arg:
            v=self.pick("Selecione o código") if p.tool=="explain" else self.ask("Qual texto devo digitar?")
            if not v:return
            return self._submit(("explique código " if p.tool=="explain" else "digite: ")+v)
        if p.tool=="organize" and not p.arg:
            v=self.pick("Escolha a pasta para organizar",True)
            if not v:return
            return self._submit("organizar pasta "+v)
        consent=core.confirmation(self.s,p)
        if consent and not self.confirm(consent+("\nFoque o editor nos próximos quatro segundos." if p.tool=="type" else "")):
            self.s.activity(p.tool,"recusado");return
        self.kill("speak")
        self.partial="";self.progress_label=None
        self.voice_buffer=""
        self.job_chat=self.conversation;self.job_save=not self.from_mic or self.s.pref("transcripts")
        self.append("Você",request);self.show("Conversas");self.last_state="pensar"
        followup=p.tool=="chat" and self.conversation.coding and models.code_question(p.arg,True)
        self.coding_chat=p.tool in ("snippet","explain") or followup
        self.conversation.coding=self.coding_chat
        self.active_tool="code_followup" if followup else p.tool
        status="Pesquisando…" if p.tool=="search" else "Lendo o código…" if p.tool in ("snippet","explain") else "Preparando resposta…"
        self.indicator.set_text(status);self.strip_status.set_text(status)
        self.progress_label=label(status,"muted")
        pack(self.view,self.progress_label);self.progress_label.show()
        self.local_request=p.arg if p.tool in ("chat","snippet","explain","search") else None
        chat_socket=None
        if self.coding_chat and self.s.pref("provider")!="ollama" and not self.s.pref("gamer"):
            if self.engine_timer:GLib.source_remove(self.engine_timer);self.engine_timer=None
            chat_socket=self.prepare_model(self.coding_chat)
        history=self.local_history if followup else []
        if self.active_tool=="chat":
            if self.conversation not in self.dialogues:
                self.dialogues[self.conversation]=deque(brain.history(self.s.db,self.conversation.id),maxlen=20)
            history=list(self.dialogues[self.conversation])
            self.open_speech()
        self.start("execute",{"op":"execute","text":request,"consent":consent,"history":history,"codigo_local":followup,
                              "delay":4 if p.tool=="type" else 1 if p.tool=="screen" else 0},145,chat_socket)
        if p.tool in ("type","screen"):self.win.iconify()
    def event(self,kind,p,obj):
        if self.jobs.get(kind) is not p:return
        if kind=="execute" and "contexto" in obj:
            self.coding_chat=True
            if self.job_chat:self.job_chat.coding=True
            self.local_request=obj["contexto"]
            return
        if "parte" in obj:
            self.partial+=obj["parte"]
            if self.active_tool=="chat":
                parts,self.voice_buffer=sentences(self.voice_buffer+obj["parte"])
                for part in parts:self.queue_phrase(part)
            if self.progress_label and self.progress_label.get_parent():
                self.progress_label.set_text(self.partial.replace("[end of text]","").strip() or "Preparando resposta…")
            return
        if "erro" in obj:
            if kind=="execute":self.close_speech()
            self.notice(obj["erro"],self.job_chat if kind=="execute" else None,self.job_save if kind=="execute" else False)
            self.last_state="preocupado";return
        if kind=="listen" and "repetir" in obj:
            self.say_answer(obj["repetir"]);self.indicator.set_text(obj["repetir"]);return
        if kind=="listen" and "mic" in obj:
            if obj["mic"]=="fala":
                self.interrupt_reply()
            elif self.active_tool or "speak" in self.jobs:return
            state={"ativo":"● Ouvindo…","fala":"● Ouvindo sua voz…","transcrevendo":"Entendendo…",
                   "ativação":"Aguardando ativação"}.get(obj["mic"],"● Ouvindo…")
            self.indicator.set_text(state);self.strip_status.set_text(state);self.last_state="escutar"
        if kind=="listen" and obj.get("texto"):
            text=obj["texto"]
            if self.s.pref("transcripts"):self.s.add("transcrição",text)
            if self.voice_search and core.plan(self.s,text).tool not in ("search","stop","panel","dock","hide","cat_only"):
                text="pesquise "+text
            self.voice_search=False
            self.from_mic=True
            try:self.submit(text)
            finally:self.from_mic=False
        if kind=="execute" and "text" in obj:
            thread=self.job_chat or self.conversation
            if self.active_tool=="chat" and self.local_request:
                turns=self.dialogues.setdefault(thread,deque(maxlen=20))
                turns.extend(({"role":"user","content":self.local_request},{"role":"assistant","content":obj["text"]}))
                if self.job_save and thread.id:brain.remember(self.s.db,thread.id,self.local_request,obj["text"])
            if self.local_request:
                thread.context=(thread.context+[{"role":"user","content":self.local_request},{"role":"assistant","content":obj["text"]}])[-4:]
                self.local_request=None
            self.progress_label=None;self.job_chat=None
            self.notice(obj["text"],thread,self.job_save);self.last_state="feliz"
            answer=obj["text"].strip()
            if self.active_tool=="chat" and self.partial:
                for part in sentences(self.voice_buffer,final=True)[0]:self.queue_phrase(part)
                self.close_speech()
            else:self.say_answer(answer,self.active_tool)

    def interrupt_reply(self):
        self.kill("speak")
        if self.active_tool=="chat":
            self.kill("execute");self.job_chat=None;self.local_request=None;self.active_tool=None
            if self.progress_label:self.progress_label.destroy();self.progress_label=None
        self.voice_buffer=""

    def open_speech(self):
        if not self.s.pref("tts") or self.s.pref("silent") or self.s.pref("gamer"):return
        if self.speech_feed is None:
            self.speech_feed=Queue()
            self.start("speak",{"op":"speak"},205,feed=self.speech_feed)

    def queue_phrase(self,phrase):
        self.open_speech()
        if self.speech_feed is None:return
        self.speech_feed.put(phrase)
        self.last_state="falar";self.strip_status.set_text("Falando…");self.indicator.set_text("Falando…")

    def close_speech(self):
        if self.speech_feed is not None:
            self.speech_feed.put(None);self.speech_feed=None

    def say_answer(self,answer,tool=None):
        self.kill("speak")
        if tool=="search":
            lines=answer.split("\n\n")[0].splitlines()
            answer=" ".join(line for line in lines if not core.search.safe_url(line))
            if len(lines)>1:answer+=". Deixei o link na conversa."
        elif tool in ("snippet","explain"):
            answer=re.sub(r"```.*?(?:```|$)","",answer.split("\n\nL1 ·")[0],flags=re.S)
            answer=answer.replace("*","").replace("`","").strip() or "Deixei a análise na conversa."
        for phrase in sentences(answer,final=True)[0]:self.queue_phrase(phrase)
        self.close_speech()
    def finished(self,kind,p,code):
        if self.jobs.get(kind) is not p:return
        if timer:=self.timers.pop(kind,None):GLib.source_remove(timer)
        self.jobs.pop(kind,None)
        if kind=="listen":self.mic_mode=None
        if kind=="execute":
            self.active_tool=None;self.job_chat=None
            if self.progress_label:
                self.progress_label.destroy();self.progress_label=None
        if kind=="speak":self.close_speech()
        if kind=="execute" and self.engine.process is not None:
            if self.engine_timer:GLib.source_remove(self.engine_timer)
            self.engine_timer=GLib.timeout_add_seconds(180,self.release_idle)
        if kind=="execute" and self.queue:self.next_job()
        if "execute" not in self.jobs:
            if "listen" not in self.jobs:
                state="Falando…" if "speak" in self.jobs else "DK AI"
                self.strip_status.set_text(state)
                self.indicator.set_text(state if "speak" in self.jobs else "Microfone desligado")
            elif "speak" not in self.jobs:
                state="Aguardando ativação" if self.mic_mode=="ativação" else "● Ouvindo…"
                self.strip_status.set_text(state);self.indicator.set_text(state)
    def next_job(self):
        if self.queue and "execute" not in self.jobs:self.submit(self.queue.pop(0))
    def listen(self,wake=False,search=False):
        previous=self.mic_mode
        if "listen" in self.jobs:
            self.kill("listen")
            if (wake==(previous=="ativação")) and self.voice_search==search:return
        if self.s.pref("gamer"):
            self.notice("O reconhecimento de voz está pausado pelo Modo Gamer.");return
        self.interrupt_reply()
        self.voice_search=search
        self.mic_mode="ativação" if wake else "conversa"
        self.indicator.set_text("Abrindo microfone…");self.strip_status.set_text("Abrindo microfone…")
        phrase=voice_config.settings()["entrada"].get("ativacao") or self.s.pref("wake")
        self.start("listen",{"op":"listen","wake":phrase if wake else None},0)
    def animate(self):
        animate=self.s.pref("animations") and not self.s.pref("gamer")
        for cat in self.cats:
            if cat.get_mapped() and (animate or cat.phase or cat.state!=self.last_state):
                cat.state=self.last_state;cat.tick(animate)
        return True
    def reminders(self):
        if self.s.pref("gamer") or self.s.pref("silent") or not self.s.pref("notify"):return True
        for r in productivity.due_items(self.s):
            self.append("Lembrete",r["body"])
            n=Gio.Notification.new("DK AI · Lembrete");n.set_body(r["body"]);self.app.send_notification("lembrete-"+str(r["id"]),n)
            productivity.acknowledge(self.s,r["id"])
            if self.view_mode=="panel":self.show("Conversas")
        return True
    def quick(self):
        if self.compact:self.compact.show_all();self.compact.present();return
        win=Gtk.Window(title="DK AI · Conversa rápida");self.compact=win
        win.set_transient_for(self.win);win.set_default_size(365,72);win.set_border_width(8)
        entry=Gtk.Entry();entry.set_placeholder_text("Seu pedido…");win.add(entry)
        def send(e):
            v=e.get_text();win.destroy();self.present();self.submit(v)
        entry.connect("activate",send);win.connect("destroy",lambda *_:setattr(self,"compact",None));win.show_all()
    def pet(self):
        if self.floating:self.floating.destroy();return
        w=Gtk.Window(title="DK · Mascote");self.floating=w
        w.set_decorated(False);w.set_keep_above(self.s.pref("above") or self.view_mode=="cat_only");w.set_resizable(False)
        w.set_app_paintable(True)
        visual=w.get_screen().get_rgba_visual()
        if visual:w.set_visual(visual)
        from .mascot import frame
        pix=frame("sentar",0,self.s.pref("size"))
        surface=Gdk.cairo_surface_create_from_pixbuf(pix,1,None)
        region=Gdk.cairo_region_create_from_surface(surface)
        w.connect("realize",lambda win:win.shape_combine_region(region))
        area=Gtk.EventBox();area.set_visible_window(False);cat=Cat(self.s.pref("size"));area.add(cat);w.add(area)
        area.set_tooltip_text("Arraste para mover. Clique duas vezes para conversar.")
        def press(widget,e):
            self.last_state="carinho"
            if e.type==Gdk.EventType.DOUBLE_BUTTON_PRESS:self.present()
            elif e.button==1:w.begin_move_drag(1,int(e.x_root),int(e.y_root),e.time)
            elif e.button==3:w.iconify()
            return True
        area.connect("button-press-event",press)
        def clear(*_):
            self.floating=None
            if cat in self.cats:self.cats.remove(cat)
        w.connect("destroy",clear);self.cats.append(cat);w.show_all()
    def quit(self):
        self.closing=True
        self.unload()
        if self.strip:self.strip.destroy()
        for k in list(self.jobs):self.kill(k)
        for i in (self.tick_id,self.due_id):GLib.source_remove(i)
        if self.floating:self.floating.destroy()
        if self.compact:self.compact.destroy()
        self.s.close();self.win.destroy();self.app.quit()
    def show(self,title):
        if self.closing:return
        self.page=title
        composer_visible=title not in ("Configurações","Modelos","Mascote","Permissões","Atividade","Atualizações","Módulos")
        self.composer.set_visible(composer_visible);self.header_stop.set_visible(not composer_visible)
        heading={"Início":"Nova conversa","Conversas":self.conversation.title or "Nova conversa","Segurança":"Ciber"}.get(title,title)
        self.heading.set_text(heading)
        self.sidebar.refresh()
        self.progress_label=None
        for w in self.view.get_children():w.destroy()
        self.cats=[c for c in self.cats if c.get_parent() is not None and c.get_toplevel() is self.floating]
        from .panels import render
        self.call(lambda:render(self,title)) if title!="Conversas" else render(self,title)
        if title=="Conversas" and self.job_chat is self.conversation and "execute" in self.jobs:
            self.progress_label=label(self.partial or "Preparando resposta…","muted")
            pack(self.view,self.progress_label)
        self.view.show_all()
        if title=="Conversas":
            adj=self.scroller.get_vadjustment()
            GLib.idle_add(once(lambda:adj.set_value(adj.get_upper()-adj.get_page_size())))
        else:self.scroller.get_vadjustment().set_value(0)
