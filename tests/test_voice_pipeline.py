import io
from importlib.util import find_spec
import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch, MagicMock

from dkai import brain, spoken, dictation
from dkai.state import Store


class VoicePipeline(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        config = Path(folder.name) / "voz.ini"
        config.write_text("[cerebro]\nprovedor=auto\n")
        env = patch.dict(
            os.environ,
            {
                "XDG_DATA_HOME": folder.name,
                "DKAI_VOICE_CONFIG": str(config),
                "GROQ_API_KEY": "",
                "GEMINI_API_KEY": "",
            },
        )
        env.start()
        self.addCleanup(env.stop)
        self.s = Store()
        self.addCleanup(self.s.close)

    def test_stream_dos_provedores(self):
        body = b'data: {"choices":[{"delta":{"content":"Tudo "}}]}\n\ndata: {"choices":[{"delta":{"content":"bem."}}]}\n\ndata: [DONE]\n'
        for name, (url, key) in brain.PROVIDERS.items():
            with (
                patch.dict(os.environ, {key: "teste"}),
                patch("urllib.request.build_opener") as opener,
            ):
                opener.return_value.open.return_value = io.BytesIO(body)
                parts = []
                history = [
                    {"role": "user" if i % 2 == 0 else "assistant", "content": str(i)}
                    for i in range(26)
                ]
                self.assertEqual(
                    brain.answer(self.s, "Oi", history, parts.append), "Tudo bem."
                )
                req = opener.return_value.open.call_args.args[0]
                payload = json.loads(req.data)
                self.assertEqual(req.full_url, url)
                self.assertTrue(payload["stream"])
                self.assertEqual(len(payload["messages"]), 22)
                self.assertEqual(parts, ["Tudo ", "bem."])

    def test_duas_frases_salvo_pedido_de_detalhes(self):
        def provider(store, prompt, history, on_text):
            parts = ["Certo, então… ", "Primeira. Se", "gunda. Terceira."]
            for part in parts:
                on_text(part)
            return "".join(parts)

        with patch.object(brain, "generate", provider):
            for prompt, expected in [
                ("Me conte.", "Certo, então… Primeira. Segunda."),
                ("Quero detalhes.", "Certo, então… Primeira. Segunda. Terceira."),
            ]:
                chunks = []
                self.assertEqual(brain.answer(self.s, prompt, on_text=chunks.append), expected)
                self.assertEqual("".join(chunks), expected)

    def test_ativacao_natural_e_pergunta(self):
        from dkai.voice import wake_command
        for called in ("E aí, DK?", "E aí e cá", "Ei, DK!"):
            self.assertEqual(wake_command(called, "Ei DK"), "")
        self.assertEqual(wake_command("E aí, dê cá, o que é CPU?", "ei dk"), "o que é CPU?")
        self.assertIsNone(wake_command("E aí, tudo bem?", "ei dk"))
        self.assertIsNone(wake_command("E aí, DK?", "Olá, gato"))

    def test_silencio_ruido_e_eco_do_pedido_de_repeticao(self):
        from dkai import voice
        samples=[None, "", "", voice.REPEAT, None, "E aí, DK?", "Que horas são?", "", ""]
        events=[]
        with (
            patch("dkai.echo.Microphone"),
            patch.object(dictation, "recognizer"),
            patch.object(dictation, "utterance", side_effect=samples+[EOFError()]),
            patch.object(dictation, "emit", side_effect=lambda k,v:events.append((k,v))),
            self.assertRaises(EOFError),
        ):
            voice.listen(volume=0)
        self.assertEqual([event for event in events if event[0]!="mic"], [
            ("repetir",voice.REPEAT), ("texto","Que horas são?"), ("repetir",voice.REPEAT)
        ])

    def test_abertura_na_mesma_frase(self):
        text = "Certo, então, vamos por partes."
        self.assertEqual(spoken.sentences(text), ([text], ""))
        def provider(store,prompt,history,on_text):
            on_text("Uma. Duas. Três.")
        with patch.object(brain,"generate",provider):
            self.assertEqual(brain.answer(self.s, "Conta."), "Uma. Duas.")

    @unittest.skipUnless(find_spec("numpy"), "requer o ambiente de voz")
    def test_eco_acumulado_nao_oculta_quem_fala_por_cima(self):
        import numpy as np
        from dkai.echo import Microphone
        rng=np.random.default_rng(5)
        reference=rng.integers(-3000,3001,(10,320),dtype=np.int16)
        with tempfile.TemporaryFile() as monitor:
            monitor.write(reference.tobytes())
            monitor.seek(0)
            mic=Microphone()
            with patch.object(mic,"process",side_effect=[None,monitor]),patch("shutil.which",return_value="parec"),mic:
                if mic.reference is None:self.skipTest("requer SpeexDSP")
                for frame in reference[:5]:
                    self.assertEqual(mic.clean(frame.tobytes()),bytes(640))
                near=(8000*np.sin(2*np.pi*200*np.arange(320)/16000)).astype(np.int16)
                retained=[]
                for frame in reference[5:]:
                    cleaned=mic.clean((frame+near).tobytes())
                    retained.append(np.max(np.abs(np.frombuffer(cleaned,dtype="<i2"))))
                self.assertGreater(max(retained),500)

    def test_stream_interrompido(self):
        with self.assertRaisesRegex(ValueError, "interrompida"):
            brain.stream([b'data: {"choices":[{"delta":{"content":"Comecei"}}]}'], None)

    def test_fala_incompleta_continua_no_piper(self):
        if find_spec("edge_tts") is None:
            self.skipTest("requer o ambiente de voz")
        from dkai import speech

        async def fail(text, voice, rate, send, word):
            word("Hoje", 0.1)
            send(bytes(speech.RATE))
            raise OSError("conexão encerrada")

        with (
            patch.object(speech, "edge", fail),
            patch.object(brain, "offline", return_value=False),
            patch.object(speech, "piper", return_value=[b"pcm"]) as piper,
        ):
            speech.generate(["Hoje temos sol."], True, lambda block: None)
            piper.assert_called_once_with("temos sol.")

    def test_fallback_apenas_sem_rede(self):
        with (
            patch("dkai.brain.offline", return_value=False),
            patch("dkai.brain.fallback", side_effect=AssertionError),
        ):
            with self.assertRaisesRegex(ValueError, "GROQ_API_KEY"):
                brain.answer(self.s, "oi")
            with (
                patch.dict(os.environ, {"GROQ_API_KEY": "teste"}),
                patch("urllib.request.build_opener") as opener,
            ):
                for code in (401, 429, 503):
                    opener.return_value.open.side_effect = urllib.error.HTTPError(
                        "https://example.com", code, "erro", {}, None
                    )
                    with self.assertRaisesRegex(ValueError, str(code)):
                        brain.answer(self.s, "oi")
        with (
            patch("dkai.brain.offline", return_value=True),
            patch("dkai.brain.fallback", return_value="Estou aqui.") as local,
        ):
            self.assertEqual(brain.answer(self.s, "oi"), "Estou aqui.")
            local.assert_called_once()

    def test_dez_trocas_por_conversa(self):
        brain.history(self.s.db, 1)
        for n in range(12):
            brain.remember(self.s.db, 1, str(n), "ok")
        brain.remember(self.s.db, 2, "separada", "ok")
        msgs = brain.history(self.s.db, 1)
        self.assertEqual(len(msgs), 20)
        self.assertEqual(msgs[0]["content"], "2")

    def test_frases_decimais_e_codigo(self):
        chunks, rest = spoken.sentences("Certo, então... O ganho foi 3.500 reais. Veja `a.b()`")
        self.assertEqual(chunks, ["Certo, então...", "O ganho foi 3.500 reais."])
        self.assertEqual(rest.strip(), "Veja `a.b()`")

    def test_normalizacao_real(self):
        if find_spec("num2words") is None:
            self.skipTest("requer o ambiente de voz")
        value = spoken.normalize(
            "**Em** 15/03/2026, às 15:30, a CPU chegou a 84% e custou R$ 3,5 mil. (nota) 😺 https://exemplo.org `x=2`"
        )
        self.assertEqual(
            value,
            "Em quinze de março de dois mil e vinte e seis, às três e meia da tarde, a cê-pê-u chegou a oitenta e quatro por cento e custou três mil e quinhentos reais.",
        )

    def test_confianca_baixa(self):
        if find_spec("numpy") is None:
            self.skipTest("requer o ambiente de voz")
        model = MagicMock()
        with patch.object(dictation, "recognizer", return_value=model):
            for segments in (
                [],
                [MagicMock(avg_logprob=-1.5, no_speech_prob=0.2, text="desligar")],
            ):
                model.transcribe.return_value = (segments, None)
                self.assertEqual(dictation.decode(dictation.wav(bytes(3200))), "")
                self.assertTrue(model.transcribe.call_args.kwargs["vad_filter"])
