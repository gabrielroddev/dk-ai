import os
import sys
import tempfile
import unittest
from unittest.mock import patch
from dkai import core, models
from dkai.state import Store

class Commands(unittest.TestCase):
    def setUp(self):
        root=tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.env=patch.dict(os.environ,{"XDG_DATA_HOME":root.name})
        self.env.start();self.addCleanup(self.env.stop)
        self.s=Store();self.addCleanup(self.s.close)

    def test_clock_without_model(self):
        with patch("dkai.models.local",side_effect=AssertionError):
            for q in ["DK, que horas são?", "Por favor, qual o horário agora?", "Você sabe me dizer que horas são?"]:
                self.assertRegex(core.execute(self.s,q),r"\b\d{2}:\d{2}\b")
            self.assertRegex(core.execute(self.s,"que dia é hoje?"),r"\d{2}/\d{2}/\d{4}")
        self.assertEqual(core.plan(self.s,"que horas são em Tóquio?").tool,"local")

    def test_partial_output(self):
        parts=[]
        value=models.completion([sys.executable,"-c","print('Olá, DK!',flush=True)"],parts.append)
        self.assertEqual(value,"Olá, DK!")
        self.assertEqual("".join(parts).strip(),value)

    def test_cloud_opt_in(self):
        self.assertEqual(core.plan(self.s,"O que é gravidade?").tool,"local")
        self.s.set("cloud_chat",True);self.s.set("offline",False)
        plan=core.plan(self.s,"O que é gravidade?")
        self.assertEqual(plan.tool,"remote")
        self.assertIn(plan.arg,core.confirmation(self.s,plan))

    def test_view_commands(self):
        for phrase,mode in [("abra","panel"),("minimize","hide"),("apenas o mascote","cat_only"),("parar tudo","stop")]:
            self.assertEqual(core.plan(self.s,phrase).tool,mode)
