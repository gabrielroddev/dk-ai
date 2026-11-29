# Desempenho observado

Medições de 29/11/2026 no Intel Core i3-6100U, 2 núcleos / 4 threads, 7,57 GiB de RAM, SSD, vídeo Intel i915, Linux Mint 22.3 XFCE. Testes em CPU. O ambiente executava outras tarefas de desenvolvimento. Os números representam amostras locais.

| Cenário | RSS observado | Condição |
| --- | ---: | --- |
| Janela GTK inicial | 73,9 MiB | Display virtual X11, janela mapeada, modelo e microfone desligados |
| Interface em modo Gamer | 74,2 MiB | Mesmo processo após ativação, sem jogo em execução |
| Inferência Qwen2.5 0,5B Q4_K_M | 556–558 MiB | RSS máximo do subprocesso, três pedidos curtos |
| Inferência Qwen2.5 1,5B Q4_K_M | 1.199–1.201 MiB | Mesma metodologia |
| Ditado Whisper base Q5_1 | Aproximadamente 241–242 MiB | RSS de pico com a CLI e o reconhecedor, entradas curtas em pt-BR |

Interface medida com psutil. Cada amostra de CPU durou três segundos e resultou em 4,7% com animação e 1,7% em Gamer, na escala por processo de 100% por CPU lógica. A janela estava disponível na coleta realizada 0,98 s após começar a construir o desktop GTK, incluindo espera deliberada de 0,6 s. Esse ensaio exclui a inicialização anterior de D-Bus e do interpretador.

### Comparação em português

llama.cpp b7830, 3 threads, contexto 2.048, temperatura zero e até 80 tokens de saída. Cada solicitação iniciou e encerrou um processo. As durações incluem carregamento. Não houve GPU.

| Pedido | Qwen 0,5B | Qwen 1,5B |
| --- | --- | --- |
| Capital do Brasil | Brasília, correto, 4,49 s | São Paulo, incorreto, 8,06 s |
| Três pastas com quatro arquivos | 34, incorreto, 4,48 s | 12, correto, 8,64 s |
| Explicar cópia de segurança em uma frase | Resposta genérica sem explicar recuperação, 5,38 s | Explicou recuperação, excedeu uma frase, 14,00 s |

A edição instalada utiliza 1,5B pela explicação e pelo acerto aritmético nesta amostra. O modelo de 0,5B usa menos memória e fica disponível no instalador. Três perguntas não caracterizam a qualidade geral. A calculadora e os comandos locais independem dessa escolha.

### Voz e disco

Um comando pt-BR de voz sintética natural levou 6,34 s para transcrever por Whisper. Uma amostra narrada de 10,7 s levou 11,41 s. O Vosk também transcreveu a narração e apresentou erros em comandos curtos sintetizados pelo eSpeak. Ambos os motores podem errar palavras. As medições de voz não estimam precisão para o microfone do proprietário.

O modelo GGUF instalado ocupa 1.117.320.736 bytes. Os recursos do Vosk ocupam aproximadamente 76 MiB, o ditado Whisper 60 MiB e as ferramentas portáteis de OCR/digitação 7,8 MiB. Nenhum modelo de conversa permanece residente entre pedidos.
