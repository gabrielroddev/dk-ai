import io
import os
import tempfile
import unittest
from unittest.mock import patch

from dkai import core, dictation, search
from dkai.state import Store

class Conversation(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        env=patch.dict(os.environ,{"XDG_DATA_HOME":tmp.name})
        env.start();self.addCleanup(env.stop)
        self.store=Store();self.addCleanup(self.store.close)

    def test_web_intent(self):
        for phrase in ("Me dá o link do GitHub!", "DK, qual é o site oficial do GitHub?",
                       "Você consegue me mandar o link do GitHub?", "Me envia o link do GitHub"):
            self.assertEqual(core.plan(self.store,phrase),core.Plan("search","GitHub"))
        self.assertEqual(core.plan(self.store,"buscar arquivo relatório").tool,"find")
        self.assertEqual(core.plan(self.store,"nota pesquise sobre mim").tool,"note")
        self.assertEqual(core.plan(self.store,"o que é uma árvore?").tool,"local")

    def test_offline_links(self):
        with patch("dkai.search.fetch",side_effect=AssertionError):
            self.assertIn("https://github.com/",core.execute(self.store,"link do GitHub"))
            self.assertIn("pausada",core.execute(self.store,"pesquise um guia GTK"))
            self.store.set("offline",False);self.store.set("gamer",True)
            self.assertIn("pausada",core.execute(self.store,"pesquise um guia GTK"))

    def test_live_links_and_fallback(self):
        self.store.set("offline",False)
        html=b'<a class="result-link" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.org%2Fmanual">Guia</a><td class="result-snippet">Um manual.</td><a class="result-link" href="file:///tmp/hidden">Local</a>'
        with patch("dkai.search.fetch",return_value=html):
            answer=core.execute(self.store,"pesquise GTK")
            self.assertEqual(answer,"Guia\nUm manual.\nhttps://example.org/manual")
        with patch("dkai.search.fetch",side_effect=OSError):
            self.assertIn("Não consegui obter resultados",core.execute(self.store,"pesquise GTK"))
        self.assertFalse(search.safe_url("https://nome:senha@example.org"))
        self.assertFalse(search.safe_url("javascript:alert(1)"))

    def test_code_as_data(self):
        code='O que a função devolve?\n```python\ndef exemplo():\n    return "desligar computador"\n```'
        context=[]
        self.store.set("cloud_chat",True);self.store.set("offline",False)
        with patch("dkai.models.local",return_value="Devolve um texto.") as model:
            result=core.execute(self.store,code,on_context=context.append)
        self.assertIn("Devolve um texto.",result)
        self.assertIn("Função exemplo",result)
        self.assertIn('return "desligar computador"',model.call_args.args[1])
        self.assertEqual(context,[model.call_args.args[1]])
        self.assertEqual(core.plan(self.store,"nota "+code).tool,"note")
        with patch("dkai.models.local",side_effect=AssertionError):
            result=core.execute(self.store,"Corrija\n```python\ndef a(:\n```")
            self.assertIn("sintaxe na linha 1",result)

    def test_named_function_in_long_code(self):
        from dkai.modules.developer import excerpt
        source="# inicial\n"*540+"def processar():\n    return 42\n"+"# fim\n"*700
        self.assertIn("return 42",excerpt(source,1600,"Como funciona processar?"))

    def test_pause_preserves_short_gap(self):
        import array
        import wave
        speech=array.array("h",[450,-450]*160).tobytes()
        silence=bytes(640)
        pcm=silence*3+speech*12+silence*18+speech*20+silence*40
        events=[]
        with tempfile.TemporaryFile() as stream,patch.object(dictation.VoiceDetector,"active",side_effect=lambda frame,rms,floor:rms>150),patch("dkai.dictation.cue") as cue,patch("dkai.dictation.emit",side_effect=lambda k,v:events.append(v)),patch("dkai.dictation.decode",return_value="pesquise GTK") as decode:
            stream.write(pcm);stream.seek(0)
            self.assertEqual(dictation.utterance(stream,60),"pesquise GTK")
        cue.assert_called_once_with(60)
        self.assertEqual(events,["ativo","fala","transcrevendo"])
        with wave.open(io.BytesIO(decode.call_args.args[0])) as recording:
            captured=recording.readframes(recording.getnframes())
        self.assertIn(speech*12+silence*18+speech*20,captured)
