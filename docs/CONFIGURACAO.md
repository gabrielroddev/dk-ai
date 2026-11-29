# Configuração

**Permissões.** A pasta inicial é `~/.local/share/dk-ai/Arquivos`. Em Permissões, selecione uma subpasta específica para leitura, organização e análise. Preautorizações são revogáveis. Operações sensíveis pedem autorização por ação. O registro de atividades conserva até 500 resultados.

**Voz.** O botão Falar e Ctrl + Espaço com a janela em foco iniciam a captura. No painel Configurações, “Escutar ativação” permite chamar o assistente por “Ei DK”. Para o Vosk em português, também é possível escolher uma frase por extenso, como “olá gato”. A conversa contínua é ligada manualmente. O indicador no cabeçalho identifica o microfone ativo. Esc cancela. A opção de gravar transcrições salva somente o texto reconhecido. Em Memória é possível editar, exportar e apagar esses itens.

**Dados.** SQLite fica em `$XDG_DATA_HOME/dk-ai/estado.sqlite3`, com o padrão XDG `~/.local/share`. O mascote pode flutuar, ficar acima de outras janelas, ser arrastado e minimizado com o botão direito. Dois cliques abrem a janela compacta. Ajuste tamanho, expressões e animação no painel Mascote.

**Rotinas e agenda.** Em Automações, use `rotina ao iniciar editor, tarefas`. A rotina roda ao abrir a primeira instância gráfica. Em Configurações, “Abrir no login” habilita a entrada XDG Autostart. O modo silencioso e o gamer adiam avisos. Ao sair desses modos, tarefas vencidas voltam à fila.

**Extensões.** Em Módulos, importe o arquivo `packaging/exemplo-extensao.json` e ative-o para usar “resumo do pc”. O manifesto associa uma frase a uma ferramenta de leitura já registrada. O executor continua aplicando as permissões da ferramenta. As extensões desta versão são declarativas.

**Nuvem.** Preencha endereço HTTPS e identificador do modelo. A chave fica no Secret Service do desktop e é associada ao endpoint exato. Uma chave vazia remove o registro. A mensagem começa com “nuvem”. Uma API pode cobrar por tokens. O histórico local e os arquivos do usuário não são anexados automaticamente.
