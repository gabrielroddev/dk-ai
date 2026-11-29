# Arquitetura

A interface GTK 3 usa a mesma API de planejamento e execução da CLI. Um plano identifica uma ferramenta do catálogo fechado e seus argumentos. O executor revalida o plano e as permissões. A interface pede confirmação local antes das operações sensíveis. Nenhuma saída de modelo, arquivo ou auditoria volta ao interpretador como comando.

SQLite guarda preferências, diretórios autorizados, registros de atividade e os itens que o proprietário manda salvar. Os subprocessos recebem vetores de argumentos. As operações gráficas longas usam um processo de trabalho cancelável. A fala e o reconhecimento funcionam em processos distintos para liberar a memória ao encerrar a escuta. As edições usam o mesmo núcleo. Módulos adicionais podem ser instalados por pacote.

O armazenamento privado segue XDG. A pasta de trabalho inicial fica em DK AI, dentro do diretório privado do aplicativo. Acrescentar outra pasta exige uma ação explícita em Permissões. A aplicação funciona sem rede para os comandos locais. Modelos opcionais usam CPU ou um serviço local já configurado. A nuvem pede consentimento por mensagem.
