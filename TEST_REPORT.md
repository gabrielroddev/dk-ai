# Relatório de testes — DK AI 0.1.0

Ambiente de referência: Linux Mint 22.3 XFCE, X11, CPU i3-6100U. A área de trabalho pessoal e o microfone físico não estavam disponíveis no ambiente de desenvolvimento. O ensaio gráfico usou Xvfb, um barramento D-Bus separado e, para a digitação, XFWM.

A suíte completa passou nos 35 testes, incluindo os três gráficos, em 32,451 s. O ensaio de voz adicional usou áudio sintético em lugar do microfone, registrou o indicador ativo, reconheceu “modo silencioso” e ativou a preferência.

### Aceitação da primeira versão

| Pedido | Resultado observado |
| --- | --- |
| Abra a Steam | Registro real steam.desktop detectado. O pedido passou pelo lançador GIO até uma entrada de teste com o mesmo ID, que criou um marcador verificável. Inicialização da Steam e login não exercitados. |
| Quanto de RAM estou utilizando? | Leitura real de memória via psutil; verificada pela CLI e no painel. |
| Abra meu editor de código | VS Code detectado pelo ID instalado com.microsoft.VSCode.desktop. Lançamento GIO validado com uma entrada substituta do mesmo ID. |
| Digite o seguinte texto | X11 e xdotool enviaram “Texto do DK AI” e um campo GTK de teste com classe Xed recebeu o texto exato. Campo real conferido depois do envio. |
| Organize esta pasta | Arquivos reais em diretórios temporários, organização, desfazer, colisões na origem e destino, links recusados e concessão revogada. |
| Analise a segurança do meu computador | Auditoria local executada sob a conta comum. O relatório identifica fontes e limites de visibilidade. |
| Verifique conexões suspeitas | Coleta real de sockets, portas e PIDs visíveis. A saída solicita contextualização dos indícios. |
| Crie um laboratório de segurança | Exercício de integridade criado; a validação detectou a alteração de uma amostra. |
| Explique este código | AST de arquivo Python lida sem execução; função identificada pelo nome. Perguntas ao modelo local também executadas em CPU. |
| Prepare meu computador para jogar | Modo ativado com medição real de RAM e retorno ao estado anterior; IA bloqueada enquanto ativo. |
| Lembre-me desta tarefa amanhã | Persistência SQLite validada, data seguinte às 09h, pontuação final aceita. Fila de entrega e confirmação também verificadas. |
| O que aparece na minha tela? | Captura X11 de janela sintética com Tesseract em português leu “Agenda local de testes”. Digitação e OCR usaram o mesmo desktop isolado. |
| Fique em modo silencioso | Preferência persistida por texto; o ditado local reconheceu a frase “modo silencioso” em áudio sintético pt-BR. |
| Pare tudo | A interface interrompeu um worker ativo antes da criação de um arquivo e esvaziou a fila. Efeitos já concluídos não são revertidos. |

### Outros ensaios

- Navegação nas 16 telas GTK, renderização das 18 expressões, janela compacta, mascote flutuante, entrada de comando e recusa de captura.
- Contratos de Ollama e do provedor remoto verificados com respostas controladas. A inferência llama.cpp e o reconhecimento Vosk/Whisper usaram os motores e modelos reais. Nenhuma chamada a um provedor pago.
- Instalação e remoção da edição de usuário sob XDG temporário. Uma tarefa criada em Lite sobreviveu à desinstalação e apareceu na edição Security.
- Resolução de dependências APT simulada para as três edições no Mint de destino. Instalação e remoção dos oito pacotes com dpkg em raiz de teste. A raiz isolada usou os IDs do usuário para propriedade dos arquivos e validou dependências separadamente via APT.
- Correções motivadas pelos ensaios: ID do VS Code na distribuição, captura da saída dos motores locais, pontuação nos lembretes, entrega de eventos de digitação em GTK e isolamento D-Bus dos testes.
- Requerem validação na sessão do proprietário: captação e reprodução físicas, taxa de reconhecimento de “Ei DK”, exibição da bandeja no painel real, login automático, lançamento do jogo, chaveiro com conta remota e fluxo de autenticação Polkit. Nenhuma ação de suspensão, desligamento ou reinicialização real foi disparada.

### Reproduzir a suíte

```sh
python3 -m unittest discover -s tests -v
```

Os três testes gráficos são habilitados explicitamente. Com Xvfb e D-Bus disponíveis:

```sh
DKAI_TEST_GUI=1 xvfb-run -a dbus-run-session -- python3 -m unittest discover -s tests -v
```

As métricas e os resultados por modelo estão em [desempenho](docs/DESEMPENHO.md).

## Atualização 0.1.1

No Mint 22.3 com XFCE/X11, a suíte passou a cobrir hora e data, confirmação de nuvem para perguntas livres, saída progressiva, alternância entre as quatro apresentações e cancelamento de uma árvore de processos. O teste de parada conferiu o encerramento do filho e descartou um evento tardio. A Faber gerou áudio pt-BR de 2,36 segundos a 22.050 Hz. A atualização foi reaplicada e preservou os dados SQLite.

No i3-6100U, a consulta da hora levou 14 ms dentro do núcleo. Com o Qwen local de 1,5B e duas perguntas diferentes, o primeiro trecho apareceu em 10,87 s a frio e em 0,66 s na segunda pergunta. As respostas completas levaram respectivamente 12,52 s e 6,10 s. São medições pontuais. O servidor de conversa usa um socket Unix privado, encerra ao parar o DK e libera o modelo após 45 segundos de inatividade.

## Atualização 0.1.2

Os 49 testes passaram com o Python do Mint e GTK em Xvfb. Uma gravação de voz Faber entrou pelo mesmo caminho do microfone. O teste verificou o sinal WAV, os estados de escuta, transcrição e pesquisa, e o link clicável da documentação do módulo sqlite3 retornado pela busca real. A mesma frase com ruído de fundo artificial também foi reconhecida. A identificação do fim da fala aguarda 0,8 s de silêncio. A transcrição da mesma gravação curta levou 8,51 s com o contexto anterior do Whisper e 1,81 s com o contexto reduzido. São medições deste computador, com áudio de teste.

O atualizador preservou alterações locais e passou em testes de migração das edições Security 0.1.1 e Lite 0.1.0. Uma segunda aplicação alterou zero arquivos. Os oito pacotes Debian 0.1.2 passaram pela verificação dos hashes.

O Qwen2.5-Coder-3B local identificou o resultado `[4, 16]` ao filtrar os pares de `[2, 5, 8]` e multiplicá-los por dois. Na continuação, identificou a saída `[]` para uma lista só de ímpares. Na primeira consulta, o painel recebeu a estrutura do código em 0,01 s e a resposta completa em 78,85 s. Na seguinte, o primeiro texto gerado chegou em 5,34 s e a resposta completa em 18,57 s.

## Atualização 0.1.3

Todos os 52 testes passaram no Python do Mint. A validação cobriu abrir e recolher o histórico, retomar conversas do banco local, trocar de conversa enquanto uma resposta é gerada e manter fora do histórico salvo os pedidos por voz quando as transcrições estão desativadas.

As capturas GTK da tela inicial, da conversa em tema escuro e das configurações do mascote confirmaram a composição dos dois temas. O Pango carregou Montserrat ExtraBold e DM Sans Bold a partir do pacote. O instalador Debian inclui as fontes, suas licenças e as expressões do gato.
