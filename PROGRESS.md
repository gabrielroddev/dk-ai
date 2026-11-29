# Progresso — 0.1.0

Primeira versão instalável para Linux Mint x86-64. Os módulos usam o catálogo de comandos da CLI e da interface. O ponto de entrada é `main.py`.

| Área | Entregue | Próxima validação ou expansão |
| --- | --- | --- |
| Linux e UI | Detecção do sistema, 16 painéis GTK, temas, tray condicional, conversa compacta, mascote SVG e 18 estados | Sessões Wayland reais, mais leitores de tela e recuperação automática após falha no login |
| IA | llama.cpp CPU, contexto transitório curto, Ollama e API remota compatível com OpenAI, confirmação por envio, chaveiro | Teste ponta a ponta com provedor pago e credencial do proprietário, Anthropic nativo e avaliação maior em português |
| Voz | Atalho local, palavra configurável, Vosk local, Whisper opcional, eSpeak NG pt-BR, silêncio, cancelamento e histórico optativo | Microfone e alto-falantes físicos, taxas de acerto do nome “DK” em ruído e diferentes sotaques |
| Produtividade | Tarefas, notas, memória com busca textual, edição, exportação e remoção, lembretes, temporizadores e rotina de login | Recuperação semântica e sincronização de calendário |
| Desktop | Aplicativos do menu, volume, listagem de janelas, OCR X11, digitação em editores simples, arquivos e recuperação, energia com confirmação | Brilho, controle amplo de janelas, acessibilidade de formulários e portais de captura no Wayland |
| Developer | Análise estática de Python, consulta a Git, explicação de código e geração de texto pelo modelo local | Alterações multi-arquivo revisáveis e executor de testes isolado |
| Gamer | Pausa e restauração dos recursos do DK, inspeção de integrações e abertura pela Steam | Perfis por jogo, encerramento automático do modo após o jogo e teste de lançamento real do Project Zomboid |
| Segurança | Auditoria local, conexões, permissões do estado, exercício de integridade, escopo documental, evidências e relatório JSON | Mais fontes locais de eventos, monitoramento de integridade contínuo, importação de relatórios de ferramentas defensivas |
| Distribuição | Instalação de usuário e Debian nas edições Lite, Complete e Security, módulos separados, SHA-256 nos downloads | Matriz adicional de versões Mint e atualização incremental do instalador |

O laboratório disponível é um exercício local de detecção de alteração de arquivos. A primeira versão não inclui orquestração de pentest, exploração de vulnerabilidades ou implantação de sistemas deliberadamente vulneráveis.

O desenvolvimento pode continuar a partir da branch main. ROADMAP.md descreve as etapas seguintes. TEST_REPORT.md distingue execução real, integração isolada e requisitos que dependem de acesso ao hardware.
