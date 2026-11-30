"""Integração gráfica. Execute em um display de teste com DKAI_TEST_GUI=1."""
import os
import time
import tempfile
import unittest
from unittest.mock import patch

@unittest.skipUnless(os.getenv("DKAI_TEST_GUI")=="1","requer display isolado")
class DesktopTests(unittest.TestCase):
    def setUp(self):
        from dkai.desktop import Desktop,Gtk,Gio
        self.Gtk=Gtk
        self.tmp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{"XDG_DATA_HOME":self.tmp.name});self.env.start()
        self.app=Gtk.Application(application_id="br.dkai.T"+self._testMethodName.replace("_",""),flags=Gio.ApplicationFlags.NON_UNIQUE)
        self.app.register(None)
        self.d=Desktop(self.app)
    def tearDown(self):
        self.d.quit();self.env.stop();self.tmp.cleanup()
    def pump(self,check,timeout=8):
        end=time.monotonic()+timeout
        while not check() and time.monotonic()<end:
            while self.Gtk.events_pending():self.Gtk.main_iteration_do(False)
            time.sleep(.012)
        self.assertTrue(check())
    def test_paineis_e_mascote(self):
        from dkai.desktop import PAGES
        from dkai.mascot import STATES,frame
        for title,_ in PAGES:
            self.d.show(title);self.assertEqual(self.d.page,title)
            self.assertGreater(len(self.d.view.get_children()),0)
        for state in STATES:self.assertEqual(frame(state,2,100).get_width(),100)
        self.d.quick();self.assertIsNotNone(self.d.compact);self.d.pet();self.assertIsNotNone(self.d.floating)
    def test_comando_e_recusa(self):
        self.d.input.set_text("calcule 6*7");self.d.enter()
        self.pump(lambda:("DK","42") in self.d.chat)
        self.d.confirm=lambda _:False
        self.d.submit("ler tela");self.assertNotIn("screen",[r[0] for r in self.d.s.db.execute("select tool from log where status='concluído'")])
    def test_cancelamento(self):
        self.d.start("execute",{"op":"execute","text":"criar arquivo tardio.txt | teste","delay":4},12)
        self.d.stop();self.assertFalse(self.d.jobs)
        self.assertFalse((self.d.s.folder/"tardio.txt").exists())

    def test_barra_painel_mascote(self):
        d=self.d
        self.assertEqual(d.view_mode,"dock")
        self.assertTrue(d.strip.get_visible())
        self.assertFalse(d.win.get_visible())
        d.submit("abra");self.assertTrue(d.win.get_visible())
        d.submit("apenas o mascote");self.assertTrue(d.floating.get_visible())
        self.assertFalse(d.win.get_visible());self.assertFalse(d.strip.get_visible())
        d.submit("minimize");self.assertFalse(d.floating.get_visible())
        d.submit("barra compacta");self.assertTrue(d.strip.get_visible())

    def test_parar_processo_filho_e_ignorar_resposta_tardia(self):
        import subprocess,sys,psutil
        from pathlib import Path
        pidfile=Path(self.tmp.name)/"filho"
        child=subprocess.Popen([sys.executable,"-c",
            "import subprocess,sys,time;from pathlib import Path;"
            "p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(20)']);"
            "Path(sys.argv[1]).write_text(str(p.pid));time.sleep(20)",str(pidfile)],start_new_session=True)
        self.d.jobs["speak"]=child
        self.pump(lambda:pidfile.exists() and pidfile.stat().st_size>0)
        pid=int(pidfile.read_text())
        self.d.stop();child.wait(timeout=3)
        self.pump(lambda:not psutil.pid_exists(pid) or psutil.Process(pid).status()==psutil.STATUS_ZOMBIE)
        self.d.event("speak",child,{"erro":"evento atrasado"})
        self.assertNotIn(("DK","evento atrasado"),self.d.chat)
        self.assertFalse(self.d.jobs)

    def test_voz_em_partes_sem_repetir(self):
        d=self.d;job=object();d.active_tool="chat";d.jobs["execute"]=job
        spoken=[];d.queue_phrase=spoken.append
        try:
            d.event("execute",job,{"parte":"A resposta já está aqui."})
            self.assertEqual(spoken,["A resposta já está aqui."])
            d.event("execute",job,{"parte":" E tem mais"})
            d.event("execute",job,{"text":"A resposta já está aqui. E tem mais"})
            self.assertEqual(spoken,["A resposta já está aqui.","E tem mais"])
        finally:d.jobs.clear()

    def test_pesquisa_por_voz_preserva_parada(self):
        d=self.d;job=object();d.jobs["listen"]=job;d.voice_search=True
        try:
            with patch.object(d,"submit") as submit:
                d.event("listen",job,{"texto":"bancos de dados"});submit.assert_called_with("pesquise bancos de dados")
                d.event("listen",job,{"texto":"pare tudo"});submit.assert_called_with("pare tudo")
        finally:d.jobs.clear()

    def test_historico_e_resposta_na_conversa_certa(self):
        d=self.d;d.s.set("tts",False)
        d.submit("calcule 2+3");first=d.conversation
        self.assertEqual(d.s.messages(first.id),[("Você","calcule 2+3"),("DK","5")])
        with patch.object(d,"start"):
            d.submit("explique a fotossíntese")
        job=object();d.jobs["execute"]=job
        try:
            d.new_chat();second=d.conversation
            d.event("execute",job,{"text":"As plantas aproveitam a luz."})
            self.assertIs(d.conversation,second);self.assertEqual(d.chat,[])
            self.assertEqual(d.s.messages(first.id)[-1],("DK","As plantas aproveitam a luz."))
            self.assertEqual(len(d.s.chats()),1)
        finally:d.jobs.clear()
        from dkai.navigation import Conversation
        saved=Conversation(first.id,first.title,loaded=False);d.select_chat(saved)
        self.assertEqual(saved.messages,d.s.messages(first.id));self.assertTrue(saved.context)

    def test_voz_privada_e_titulo_do_historico(self):
        d=self.d;d.s.set("tts",False);d.from_mic=True
        d.submit("que horas são");self.assertEqual(len(d.s.chats()),0)
        d.from_mic=False;d.submit("calcule 1+1")
        self.assertEqual(d.s.chats()[0]["title"],"calcule 1+1")
        self.assertEqual(len(d.s.messages(d.conversation.id)),2)

    def test_barra_recolhivel_e_abas(self):
        d=self.d;d.present();self.assertTrue(d.sidebar.drawer.get_visible())
        d.sidebar.toggle_history();d.win.show_all()
        self.assertFalse(d.sidebar.drawer.get_visible());self.assertTrue(d.s.pref("sidebar_closed"))
        self.assertEqual(set(d.sidebar.buttons),{"Início","Conversas","Segurança","Gamer","Configurações"})
        d.sidebar.open_history();self.assertTrue(d.sidebar.drawer.get_visible())
        for tab in ("Geral","Mascote","Áudio","Modelos","Ferramentas"):
            d.settings_tab=tab;d.show("Configurações")
            self.assertGreater(len(d.view.get_children()),1)
        d.s.set("theme","escuro");d.theme()
        self.assertTrue(d.strip.get_style_context().has_class("dark"))

    def test_falar_por_cima_cancela_audio_e_geracao(self):
        d=self.d;listener=object();job=object();d.jobs.update(listen=listener,execute=job,speak=object())
        d.active_tool="chat";d.voice_buffer="restante"
        try:
            with patch.object(d,"kill",side_effect=lambda name:d.jobs.pop(name,None)):
                d.event("listen",listener,{"mic":"fala"})
            self.assertEqual(d.jobs,{"listen":listener});self.assertEqual(d.voice_buffer,"")
            d.event("execute",job,{"parte":"resultado tardio"});self.assertEqual(d.partial,"")
        finally:d.jobs.clear()
