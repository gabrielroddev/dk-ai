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
