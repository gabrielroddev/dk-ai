import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from dkai import core,extensions,models,productivity,system
from dkai.state import Store

class Commands(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{"XDG_DATA_HOME":self.tmp.name});self.env.start()
        self.s=Store()
    def tearDown(self):
        self.s.close();self.env.stop();self.tmp.cleanup()
    def run_cmd(self,text,yes=False):return core.execute(self.s,text,yes)

    def test_aceitacao_14_frases(self):
        phrases=[("Ei, DK, abra a Steam.","steam"),("DK, quanto de memória RAM estou utilizando?","ram"),
            ("DK, abra meu editor de código.","editor"),("DK, digite o seguinte texto.","type"),
            ("DK, organize esta pasta.","organize"),("DK, analise a segurança do meu computador.","audit"),
            ("DK, verifique se existem conexões suspeitas.","connections"),("DK, crie um laboratório de segurança.","lab"),
            ("DK, explique este código.","explain"),("DK, prepare meu computador para jogar.","gamer_on"),
            ("DK, lembre-me desta tarefa amanhã.","remind"),("DK, o que está aparecendo na minha tela?","screen"),
            ("DK, fique em modo silencioso.","silent"),("DK, pare tudo que estiver executando.","stop")]
        for phrase,t in phrases:
            with self.subTest(phrase=phrase):self.assertEqual(core.plan(self.s,phrase).tool,t)

    def test_ram_real(self):self.assertIn("GiB",self.run_cmd("ram"))
    def test_sem_shell(self):
        self.assertEqual(core.plan(self.s,"abra a Steam; rm -rf nada").tool,"local")
        self.assertEqual(core.plan(self.s,"nota: DK, reiniciar computador").tool,"note")
    def test_calculadora(self):
        self.assertEqual(self.run_cmd("calcule (2+3)*4"),"20")
        for v in ["2**100000","1/0","open('x')","9"*116]:
            with self.assertRaises((ValueError,SyntaxError,ArithmeticError)):self.run_cmd("calcule "+v)
    def test_persistencia(self):
        self.run_cmd("memorize Cabos na caixa verde");self.run_cmd("nota texto");self.run_cmd("tarefa backup")
        self.s.close();self.s=Store()
        self.assertIn("Cabos",self.run_cmd("buscar memória caixa"))
        self.assertIn("texto",self.run_cmd("notas"));self.assertIn("backup",self.run_cmd("tarefas"))
    def test_conclusao(self):
        self.run_cmd("tarefa comentar");self.run_cmd("concluir tarefa 1")
        self.assertTrue(self.s.items("tarefa")[0]["done"])
    def test_lembretes(self):
        dt=datetime(2026,11,29,23,59)
        self.assertEqual(productivity.remind("revisar amanhã às 9h30",dt),("revisar","2026-11-30T09:30:00"))
        self.assertEqual(productivity.remind("teste em 2 minutos",dt)[1],"2026-11-30T00:01:00")
        self.run_cmd("lembre-me desta tarefa amanhã.")
        self.assertIn("09:00",self.run_cmd("tarefas"))
    def test_entrega_lembrete(self):
        k=self.s.add("tarefa","passada","2020-01-01T09:00:00")
        self.assertEqual(productivity.due_items(self.s)[0]["id"],k)
        productivity.acknowledge(self.s,k);self.assertFalse(productivity.due_items(self.s))
    def test_silencioso(self):
        self.run_cmd("fique em modo silencioso");self.assertTrue(self.s.pref("silent"))
    def test_organizacao_e_recuperacao(self):
        self.run_cmd("criar arquivo ideias.txt | anotações")
        with self.assertRaises(core.Consent):self.run_cmd("organize esta pasta")
        self.run_cmd("organize esta pasta",True);self.assertTrue((self.s.folder/"Documentos/ideias.txt").exists())
        self.run_cmd("desfazer organização",True);self.assertEqual((self.s.folder/"ideias.txt").read_text(),"anotações")
    def test_colisao_na_origem(self):
        self.run_cmd("criar arquivo x.txt | versão 1");self.run_cmd("organize esta pasta",True)
        self.run_cmd("criar arquivo x.txt | versão 2");self.run_cmd("desfazer organização",True)
        self.assertEqual((self.s.folder/"x.txt").read_text(),"versão 2")
        self.assertEqual((self.s.folder/"Documentos/x.txt").read_text(),"versão 1")
    def test_colisao_no_destino(self):
        self.run_cmd("criar arquivo x.txt | novo")
        (self.s.folder/"Documentos").mkdir();(self.s.folder/"Documentos/x.txt").write_text("antigo")
        self.run_cmd("organize esta pasta",True)
        self.assertEqual((self.s.folder/"Documentos/x.txt").read_text(),"antigo")
    def test_destino_link(self):
        (self.s.folder/"Imagens").symlink_to(self.tmp.name)
        self.run_cmd("criar arquivo foto.png | x");self.run_cmd("organize esta pasta",True)
        self.assertTrue((self.s.folder/"foto.png").exists());self.assertFalse((Path(self.tmp.name)/"foto.png").exists())
    def test_limites_de_pasta(self):
        for name in ["../fora.txt","/etc/passwd"]:
            with self.assertRaises(ValueError):self.run_cmd("ler arquivo "+name,True)
        (self.s.folder/"link").symlink_to("/etc/passwd")
        with self.assertRaises(ValueError):self.run_cmd("ler arquivo link",True)
    def test_arquivo_exclusivo(self):
        self.run_cmd("criar arquivo x.txt | original")
        with self.assertRaises(FileExistsError):self.run_cmd("criar arquivo x.txt | novo")
    def test_concessao_revogavel(self):
        self.s.set("grant_organizar",True);self.run_cmd("organize esta pasta")
        self.s.set("grant_organizar",False)
        with self.assertRaises(core.Consent):self.run_cmd("organize esta pasta")
    def test_aprovacao_sensivel(self):
        for v in ["ler tela","conexões","reiniciar computador","desligar computador","bloquear tela"]:
            with self.assertRaises(core.Consent):self.run_cmd(v)
    def test_wayland(self):
        with patch.dict(os.environ,{"XDG_SESSION_TYPE":"wayland"}),self.assertRaisesRegex(ValueError,"X11"):
            system.type_text("oi")
    def test_seguranca(self):
        result=self.run_cmd("auditoria",True);self.assertIn("processos",result)
        self.assertIn("conex",self.run_cmd("conexões",True).lower())
    def test_exercicio(self):
        self.run_cmd("criar laboratório");folder=next(self.s.folder.glob("exercicio-*"))
        self.assertIn("verificada",self.run_cmd("verificar laboratório "+str(folder)))
        (folder/"amostra.txt").write_text("segunda versão")
        self.assertIn("Alteração detectada",self.run_cmd("verificar laboratório "+str(folder)))
    def test_developer(self):
        (self.s.folder/"a.py").write_text("def dobro(n):\n    return n * 2\n")
        self.assertIn("Função dobro",self.run_cmd("explique código a.py",True))
    def test_relatorio(self):
        self.run_cmd("registrar escopo inventário local, dono presente")
        self.run_cmd("registrar evidência operador | atualização pendente")
        self.run_cmd("gerar relatório de segurança",True)
        j=json.loads(next(self.s.folder.glob("relatorio-*.json")).read_text())
        self.assertEqual(j["evidências"][0]["fonte"],"operador")
    def test_gamer_reversivel(self):
        self.s.set("animations",True);self.run_cmd("prepare meu computador para jogar")
        self.assertTrue(self.s.pref("gamer"));self.assertTrue(self.s.pref("animations"))
        with self.assertRaisesRegex(ValueError,"pausada"):self.run_cmd("olá")
        self.run_cmd("sair do modo gamer");self.assertFalse(self.s.pref("gamer"))
    def test_rotina_limitada(self):
        self.run_cmd("rotina ao iniciar editor, tarefas",True)
        self.assertEqual(self.s.pref("startup"),["editor","tarefas"])
        with self.assertRaises(ValueError):self.run_cmd("rotina ao iniciar desligar computador",True)
    def test_extensao_inativa(self):
        p=Path(__file__).resolve().parents[1]/"packaging/exemplo-extensao.json";extensions.install(self.s,p)
        self.assertEqual(core.plan(self.s,"resumo do pc").tool,"local")
        with self.s.db:self.s.db.execute("update extensions set active=1")
        self.assertEqual(core.plan(self.s,"resumo do pc").tool,"monitor")
    def test_nuvem(self):
        with patch("dkai.models.post") as post:
            with self.assertRaisesRegex(ValueError,"desativado"):self.run_cmd("nuvem texto",True)
            self.s.set("offline",False)
            with self.assertRaisesRegex(core.Consent,"cobrança"):self.run_cmd("nuvem texto")
            post.assert_not_called()
    def test_endpoint(self):
        for v in ["http://example.org","https://secret@server.org","https://example.org/?token=abc"]:
            with self.assertRaises(ValueError):models.endpoint(v)
    def test_logs_sem_conteudo(self):
        self.run_cmd("nota detalhe particular")
        self.assertNotIn("particular",str([dict(r) for r in self.s.db.execute("select * from log")]))
    def test_desativar_modulo(self):
        self.s.set("disabled_security",True)
        with self.assertRaisesRegex(ValueError,"desativado"):self.run_cmd("auditoria",True)
    def test_ativacao(self):
        from dkai.voice import wake_command
        self.assertEqual(wake_command("Ei dê cá, minhas tarefas","Ei DK"),"minhas tarefas")
        self.assertIsNone(wake_command("minhas tarefas","Ei DK"))
        self.assertEqual(wake_command("Olá gato modo silencioso","olá gato"),"modo silencioso")
