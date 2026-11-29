import os
import tempfile
import unittest
from unittest.mock import patch
from dkai.state import Store
from dkai import models,core

class Providers(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{"XDG_DATA_HOME":self.tmp.name});self.env.start();self.s=Store()
    def tearDown(self):
        self.s.close();self.env.stop();self.tmp.cleanup()
    def test_ollama_descarrega(self):
        self.s.set("provider","ollama")
        with patch("dkai.models.post",return_value={"message":{"content":"olá"}}) as post:
            self.assertEqual(models.local(self.s,"bom dia"),"olá")
            url,body=post.call_args.args
            self.assertEqual(url,"http://127.0.0.1:11434/api/chat")
            self.assertEqual(body["keep_alive"],0)
    def test_remoto_confirmado(self):
        self.s.set("offline",False);self.s.set("remote_model","modelo-de-teste")
        with patch("dkai.models.secret",return_value="teste"),patch("dkai.models.post",return_value={"choices":[{"message":{"content":"reiniciar computador"}}]}) as send:
            self.assertEqual(core.execute(self.s,"nuvem oi",True),"reiniciar computador")
            self.assertEqual(send.call_args.args[1]["messages"][-1]["content"],"oi")
            self.assertEqual([r[0] for r in self.s.db.execute("select tool from log")],["remote"])
