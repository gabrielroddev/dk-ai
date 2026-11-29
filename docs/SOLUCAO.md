# Solução de problemas

| Sintoma | Verificação |
| --- | --- |
| Comando dk-ai ausente no terminal | Abra pelo menu ou use `~/.local/bin/dk-ai`. Confira se `~/.local/bin` está no PATH. |
| Janela não abriu | Execute `dk-ai --diagnostico` e confira a sessão XFCE, Cinnamon ou MATE. A CLI funciona sem display. |
| Sem fala | Ative “Ler respostas em voz alta”, saia do modo silencioso e teste `dk-ai --falar 'Olá'`. O áudio usa o reprodutor da sessão PulseAudio ou ALSA. |
| Ditado impreciso | Clique em Falar, aguarde o indicador, fale uma frase e faça uma pausa. Use Whisper para ditado curto. Em locais ruidosos, mude a palavra de ativação ou use o teclado. |
| Microfone indisponível | Confira o dispositivo de entrada no controle de som do Mint e se `arecord -l` lista o hardware. O DK usa o dispositivo ALSA padrão. |
| IA local indisponível | Instale o modelo com o script ou selecione Ollama e um modelo já disponível no servidor local. Saia do Modo Gamer. |
| Digitação / OCR indisponível | Confira X11 e as dependências opcionais. Para digitar, confirme e foque um editor simples em quatro segundos. Wayland requer integrações nativas adicionais. |
| API retorna erro | Confira modelo, URL HTTPS, chaveiro desbloqueado, conexão e confirmação do envio. |
| Lembrete atrasado | Reabra o DK e confira notificações, horário, modo gamer e silencioso. |
| Ícone da bandeja ausente | Confira o plugin Status Notifier do XFCE. Sem host de bandeja detectável, o início em segundo plano abre a janela. |
