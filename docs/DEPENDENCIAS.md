# Dependências e fontes

O núcleo usa Python 3.10+, GTK 3, PyGObject, librsvg e psutil. O instalador APT lista os pacotes por função. Dependências da distribuição preservam suas licenças. Os motores e modelos opcionais são obtidos separadamente, com SHA-256 fixado nos scripts.

| Componente | Finalidade e origem |
| --- | --- |
| llama.cpp b7830 | Inferência local CPU, licença MIT. [Projeto](https://github.com/ggml-org/llama.cpp/releases/tag/b7830) |
| Qwen2.5 Instruct GGUF | Modelos Q4_K_M comparados. [0,5B](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) e [1,5B](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) |
| Vosk 0.3.45 | Motor de reconhecimento local. [PyPI](https://pypi.org/project/vosk/0.3.45/) |
| Vosk small PT 0.3 | Modelo leve para português, Apache 2.0. [Catálogo e taxas de erro publicadas](https://alphacephei.com/vosk/models) |
| whisper.cpp 1.7.6 | Motor CPU compilado, MIT. [Fonte](https://github.com/ggml-org/whisper.cpp/releases/tag/v1.7.6) e [modelo base multilíngue quantizado](https://huggingface.co/ggerganov/whisper.cpp) |
| eSpeak NG | Síntese offline pt-BR pela biblioteca da distribuição. [Projeto](https://github.com/espeak-ng/espeak-ng) |
| Ollama | Adaptador opcional com keep_alive zero. [API de chat](https://docs.ollama.com/api/chat) |
| Piper Faber | Amostra pública pt-BR usada apenas na verificação do reconhecimento. [Amostra](https://huggingface.co/rhasspy/piper-voices/tree/main/pt/pt_BR/faber/medium/samples) |

Ferramentas opcionais incluem arecord, paplay, xdotool, xprop, wmctrl, tesseract-ocr-por, pactl, loginctl, Git, libsecret e Ayatana AppIndicator. A versão do pacote Debian é independente da versão dos modelos.
