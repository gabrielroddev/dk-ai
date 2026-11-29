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
        self.d.jobs["speak"]=child;self.d.continuous=True;self.d.resume_wake=True
        self.pump(lambda:pidfile.exists() and pidfile.stat().st_size>0)
        pid=int(pidfile.read_text())
        self.d.stop();child.wait(timeout=3)
        self.pump(lambda:not psutil.pid_exists(pid) or psutil.Process(pid).status()==psutil.STATUS_ZOMBIE)
        self.d.event("speak",child,{"erro":"evento atrasado"})
        self.assertNotIn(("DK","evento atrasado"),self.d.chat)
        self.assertFalse(self.d.jobs or self.d.resume_wake or self.d.continuous)

    def test_voz_em_partes_sem_repetir(self):
        d=self.d;job=object();speaking=object()
        d.active_tool="local";d.jobs["execute"]=job
        d.s.set("tts",True);spoken=[]
        def speak(answer,tool=None):
            spoken.append(answer);d.jobs["speak"]=speaking
        d.say_answer=speak
        try:
            d.event("execute",job,{"parte":"A resposta já está aqui."})
            d.event("execute",job,{"parte":" E tem mais."})
            self.assertEqual(spoken,["A resposta já está aqui."])
            d.event("execute",job,{"text":"A resposta já está aqui. E tem mais."})
            d.finished("speak",speaking,0)
            self.assertEqual(spoken,["A resposta já está aqui.","E tem mais."])
        finally:d.jobs.clear()

    def test_pesquisa_por_voz_preserva_parada(self):
        d=self.d;job=object();d.jobs["listen"]=job;d.voice_search=True
        try:
            with patch.object(d,"submit") as submit:
                d.event("listen",job,{"texto":"bancos de dados"});submit.assert_called_with("pesquise bancos de dados")
                d.event("listen",job,{"texto":"pare tudo"});submit.assert_called_with("pare tudo")
        finally:d.jobs.clear()
