# DK AI

Assistente pessoal em português para Linux Mint, com interface GTK 3, mascote felino, voz offline e comandos locais. Versão 0.1.3.

![Painel inicial do DK AI](docs/inicio.png)

![Barra compacta](docs/barra.png)

## Painel e histórico

Use o primeiro ícone da barra esquerda para recolher ou expandir a lista. **Nova conversa** inicia um chat. Clique em um título do histórico para retomá-lo. As conversas de texto ficam salvas nesta conta Linux. Para guardar também os pedidos por voz, ative **Configurações → Áudio → Salvar transcrições**.

A engrenagem no rodapé reúne tema, mascote, áudio, modelos e ferramentas. Os títulos usam Montserrat ExtraBold e os textos usam DM Sans Bold, incluídas no aplicativo.

![Histórico no tema escuro](docs/historico-escuro.png)

## Barra e comandos de voz

O DK abre em uma barra centralizada no topo do monitor principal no X11. Clique em **Ei DK** para habilitar a escuta por ativação. Com ela ativa, diga **abra**, **minimize**, **apenas o mascote** ou **barra compacta**. Para perguntas livres, use **Ei DK** antes do pedido. Clique duas vezes no gato para voltar ao painel. Com tudo minimizado, também é possível reabrir pelo menu do Mint.

**Parar** na barra e **Parar tudo** no painel interrompem os trabalhos do DK, a fala e a escuta. O DK responde à hora e à data com o relógio local. A conversa com llama.cpp exibe a resposta durante a geração. Para perguntas que exigem outro modelo, o painel Modelos permite usar um provedor remoto com confirmação por mensagem.

A voz neural brasileira Faber usa o Piper local. Em uma nova instalação, execute `bash scripts/instalar-faber.sh` e selecione **Configurações → Áudio → Faber**. Sem o modelo instalado, o DK usa a voz eSpeak. [Modelo Faber](https://huggingface.co/rhasspy/piper-voices/tree/main/pt/pt_BR/faber/medium)

## Abrir

Procure **DK AI** no menu de aplicativos ou execute `dk-ai`. Peça **quanto de memória RAM estou utilizando?**, **calcule 12*4**, **lembre-me de revisar o projeto amanhã às 9h30** ou **ajuda**. O botão **Falar** dá um sinal curto ao abrir o microfone e envia a pergunta depois da pausa. O modo silencioso mantém o sinal visual. **Esc** interrompe o trabalho da interface, a escuta e a fala. Em **Configurações**, ative a leitura em voz alta, ajuste a voz e habilite “Ei DK” quando quiser.

## Pesquisa e código

Diga **“Me dá o link do GitHub”** ou **“Pesquise sobre bancos de dados SQLite em Python”**. Em **Pesquisar** na barra ou na lupa do campo de mensagem, basta falar o assunto. O DK mostra títulos, trechos e links clicáveis. A consulta explícita segue para o DuckDuckGo e, se necessário, para o Bing. O áudio é reconhecido no computador. Em modo offline, sites do catálogo continuam disponíveis e as outras consultas geram um link para abrir no navegador.

Clique em **Código** ao lado do campo de mensagem, cole um trecho e escreva sua pergunta. Em **Developer → Selecionar código**, você pode analisar um arquivo autorizado. Faça perguntas de acompanhamento na mesma conversa. O DK também indica linhas e erros de sintaxe em Python. Para instalar o modelo de código opcional, execute `python3 scripts/runtime.py codigo` (download de 2,1 GB). Ele usa o motor llama.cpp da instalação local. [Qwen2.5-Coder-3B-Instruct](https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct-GGUF)

## Instalação para uma conta

No diretório do código-fonte, escolha uma edição e execute:

```sh
./scripts/instalar.sh security
```

O instalador cria o comando em `~/.local/bin` e a entrada no menu. O núcleo usa as dependências GTK e Python da distribuição. Se faltarem bibliotecas, execute `./scripts/instalar-dependencias.sh base`. A instalação em conta dispensa sudo. Administrar pacotes APT pode solicitar autenticação.

| Edição | Módulos |
| --- | --- |
| lite | Interface, mascote, voz, IA, arquivos, automações, memória e agenda |
| complete | Lite + Developer, Gamer e auditoria defensiva |
| security | Complete + escopos documentais, evidências e relatório de investigação |

### Modelos offline

Os scripts abaixo fazem downloads explícitos. O Git e os pacotes do núcleo contêm código, arte e instaladores. Os modelos ficam na área privada do proprietário.

```sh
./scripts/instalar-voz.sh
./scripts/instalar-modelo.sh --modelo 1.5b
```

Vosk usa o microfone em segundo plano apenas ao ativar a escuta. O eSpeak NG sintetiza português brasileiro. O ditado Whisper é opcional, usa CPU e exige `cmake`, `build-essential` e `curl` para compilação. Ele melhora o reconhecimento manual. Para habilitá-lo, execute `./scripts/instalar-ditado.sh`. Para um modelo de conversa menor, escolha `0.5b` ao instalar. Modelos já existentes são preservados.

O complemento `./scripts/instalar-desktop-local.sh` instala ferramentas de OCR e digitação em sua conta usando pacotes do índice APT. Também é possível instalar as integrações da distribuição com `./scripts/instalar-dependencias.sh desktop`.

### Pacotes Debian

Baixe e extraia o [instalador com os oito pacotes Debian](distribuicao/DK-AI-0.1.3-linux-mint.zip). Com os arquivos na mesma pasta, execute:

```sh
bash instalar-deb.sh security .
```

Para reconstruir os pacotes no repositório, execute `python3 scripts/empacotar.py dist`. As edições são metapacotes. Os módulos têm pacotes separados. Os instaladores de voz, IA e ferramentas de desktop ficam em `/usr/lib/dk-ai/scripts` na instalação Debian.

### Desinstalação

Instalação de usuário: execute `./scripts/desinstalar.sh` no repositório ou `~/.local/share/dk-ai/app/scripts/desinstalar.sh` na conta instalada. Instalação Debian: use o gerenciador de pacotes para remover os pacotes instalados com o prefixo `dk-ai-`. Suas tarefas, memórias, relatórios e modelos permanecem em `~/.local/share/dk-ai`.

## Recursos e verificação

- Autorize pastas e categorias em **Permissões**. A organização inclui recuperação por nome e identidade do arquivo.
- **Developer** analisa Python sem importar o código, explica outros textos pelo modelo local e consulta Git. **Gamer** pausa IA, animações e notificações enquanto ativo.
- **Segurança** faz auditoria local e cria exercícios de integridade. **Security** acrescenta registro de escopo, evidências com fonte e geração de relatório JSON.
- Em **Modelos**, configure Ollama ou um endpoint de chat compatível com OpenAI. Conversas comuns usam o motor local. Para usar uma API, desative o modo offline e inicie a mensagem com **nuvem**. O diálogo mostra o conteúdo e o destino antes do envio.
- Os lembretes são entregues com o DK aberto. Itens vencidos ficam pendentes até a próxima abertura. A opção de iniciar com a sessão está em **Configurações**.

Consulte [configuração](docs/CONFIGURACAO.md), [solução de problemas](docs/SOLUCAO.md), [testes](TEST_REPORT.md), [desempenho](docs/DESEMPENHO.md), [segurança](SECURITY.md) e [progresso](PROGRESS.md).
