# Relatório de segurança da primeira versão

**Modelo de confiança.** O usuário local administra a própria conta. DK roda sem root. O terminal, a interface e a escuta explícita são entradas de comandos. Documentos, respostas de modelos e resultados de ferramentas são exibidos como dados. O aplicativo não converte a resposta de IA em uma sequência de comandos.

**Controles verificados.** Catálogo fechado, argumentos separados sem shell, confirmação por operação, envio remoto por HTTPS sem redirecionamentos, bloqueio no modo offline, chaveiro por endpoint, histórico de atividades sem argumentos. Permissões de pastas são verificadas antes de operações locais. Criar arquivo usa abertura exclusiva. Organização ignora links e colisões, usa um diário e confere dispositivo/inode na recuperação. Encerramentos e energia são encaminhados ao logind, sujeito à política da sessão. A aplicação recusa iniciar como root.

**Escopo de segurança.** A defesa observa a máquina local. Portas e conexões são evidências a contextualizar. Os exercícios usam texto e SHA-256 em um diretório novo. Escopos e evidências no módulo de investigação são registros documentais. Resultados são limitados à visibilidade do usuário, ao instante da coleta e às fontes disponíveis.

**Limites.** A mesma conta Linux pode ler o banco local, modificar extensões ou alterar arquivos durante uma operação. O controle de pastas não substitui isolamento do sistema contra código hostil que já controla a conta. Digitação exige um editor simples com foco. O foco do X11 pode mudar durante a operação. O DK não garante recuperação de arquivos que terceiros modificaram ou removeram. OCR pode mostrar conteúdo privado na conversa da sessão. Encerrar a interface remove o histórico transitório. O botão Parar interrompe o trabalho do DK, sem reverter efeitos já concluídos ou fechar aplicativos externos abertos anteriormente.

**Validação.** A suíte cobre consentimento, travessia de diretórios, links simbólicos, colisões, revogação, injeção de comandos em texto, ausência de conteúdo pessoal nos logs e saída de provedor tratada como texto. É uma revisão interna desta versão. Consulte TEST_REPORT.md.
