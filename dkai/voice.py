"""Entrada de voz com Faster Whisper e ativação local por palavra."""
import ctypes as C
import json
import os
import re
import unicodedata
import wave
from pathlib import Path
from collections import deque
from .state import data_dir

def voice_assets():
    base=Path(os.environ.get("DKAI_VOICE") or data_dir()/"voz")
    return base if base.is_dir() else Path("/usr/lib/dk-ai-voice")

class Recognizer:
    def __init__(self):
        base=voice_assets()
        if not (base/"libvosk.so").is_file() or not (base/"modelo"/"final.mdl").is_file():
            raise ValueError("Instale o módulo de voz em scripts/instalar-voz.sh.")
        self.lib=C.CDLL(str(base/"libvosk.so"))
        signatures={"vosk_set_log_level":([C.c_int],None),"vosk_model_new":([C.c_char_p],C.c_void_p),
            "vosk_recognizer_new":([C.c_void_p,C.c_float],C.c_void_p),
            "vosk_recognizer_accept_waveform":([C.c_void_p,C.c_char_p,C.c_int],C.c_int),
            "vosk_recognizer_result":([C.c_void_p],C.c_char_p),
            "vosk_recognizer_free":([C.c_void_p],None),"vosk_model_free":([C.c_void_p],None)}
        for name,(args,result) in signatures.items():
            f=getattr(self.lib,name); f.argtypes=args; f.restype=result
        self.lib.vosk_set_log_level(-1)
        self.model=self.lib.vosk_model_new(os.fsencode(base/"modelo"))
        if not self.model: raise ValueError("O Vosk recusou o modelo de voz.")
        self.rec=self.lib.vosk_recognizer_new(self.model,16000)
        if not self.rec:
            self.lib.vosk_model_free(self.model)
            raise ValueError("Falha ao iniciar o reconhecedor.")

    def feed(self,buf):
        if self.lib.vosk_recognizer_accept_waveform(self.rec,buf,len(buf)):
            return json.loads(self.lib.vosk_recognizer_result(self.rec)).get("text","")
        return ""

    def close(self):
        self.lib.vosk_recognizer_free(self.rec)
        self.lib.vosk_model_free(self.model)

def transcribe(path):
    from . import dictation
    with wave.open(str(path),"rb") as f:
        if (f.getnchannels(),f.getsampwidth(),f.getframerate()) != (1,2,16000):
            raise ValueError("Use WAV PCM mono de 16 bits e 16 kHz.")
        if f.getnframes()>16000*60:raise ValueError("Use trechos de até um minuto.")
        return dictation.decode(dictation.wav(f.readframes(f.getnframes()))) or "Pode repetir, por favor?"

def wake_command(text,wake):
    def norm(s):
        return " ".join(re.sub(r"[^\w ]"," ",unicodedata.normalize("NFKD",s.lower()).encode("ascii","ignore").decode()).split())
    keys=[norm(wake)]
    if keys==["ei dk"]: keys+=["ei de ca","ei de que","ei de ka","ei dica","ei deka","ei deca"]
    phrase=norm(text)
    for key in keys:
        if phrase==key or phrase.startswith(key+" "): return phrase[len(key):].strip()
    return None

def listen(wake=None,volume=80):
    from concurrent.futures import ThreadPoolExecutor
    from . import dictation
    from .echo import Microphone
    with ThreadPoolExecutor(max_workers=1) as loader,Microphone() as microphone:
        ready=loader.submit(dictation.recognizer,dictation.model_name())
        r=Recognizer() if wake else None
        try:
            recent=deque(maxlen=800)
            armed=not wake
            first=True
            while True:
                if not armed:
                    dictation.emit("mic","ativação")
                    while True:
                        chunk=os.read(microphone.stream.fileno(),640)
                        if not chunk:raise ValueError("O microfone foi desconectado.")
                        if len(chunk)==640:chunk=microphone.clean(chunk)
                        recent.append(chunk)
                        phrase=r.feed(chunk)
                        if not phrase:continue
                        frames=b"".join(recent);recent.clear()
                        command=wake_command(phrase,wake)
                        if command is None and phrase in ("abra","minimize","apenas o mascote","parar tudo","pare tudo","barra compacta"):
                            dictation.emit("texto",phrase);continue
                        if command is not None:
                            if command:
                                ready.result()
                                spoken=dictation.decode(dictation.wav(frames))
                                request=wake_command(spoken,wake)
                                if request:dictation.emit("texto",request)
                                else:dictation.emit("repetir","Pode repetir, por favor?")
                            armed=True;first=not bool(command);break
                ready.result()
                text=dictation.utterance(microphone.stream,volume,microphone.clean,first)
                if text:dictation.emit("texto",text)
                elif text=="" or first:dictation.emit("repetir","Pode repetir, por favor?")
                if text is None and wake:armed=False
                first=False
        finally:
            if r:r.close()
