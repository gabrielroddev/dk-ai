"""Captura local em memória e transcrição com o núcleo C do Vosk."""
import ctypes as C
import json
import os
import re
import select
import shutil
import subprocess
import sys
import time
import unicodedata
import wave
from pathlib import Path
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
            "vosk_recognizer_result":([C.c_void_p],C.c_char_p),"vosk_recognizer_final_result":([C.c_void_p],C.c_char_p),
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

    def finish(self):
        return json.loads(self.lib.vosk_recognizer_final_result(self.rec)).get("text","")

    def close(self):
        self.lib.vosk_recognizer_free(self.rec)
        self.lib.vosk_model_free(self.model)

def transcribe(path):
    from . import dictation
    with wave.open(str(path),"rb") as f:
        if (f.getnchannels(),f.getsampwidth(),f.getframerate()) != (1,2,16000):
            raise ValueError("Use WAV PCM mono de 16 bits e 16 kHz.")
        if dictation.ready():
            if f.getnframes()>16000*60:raise ValueError("Use trechos de até um minuto para ditado.")
            return dictation.decode(dictation.wav(f.readframes(f.getnframes())))
        r=Recognizer()
        try:
            words=[]
            while block:=f.readframes(4000): words.append(r.feed(block))
            return " ".join(filter(None,[*words,r.finish()]))
        finally: r.close()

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
    from . import dictation
    if dictation.ready() and not wake:return dictation.capture(volume)
    if not shutil.which("arecord"): raise ValueError("Instale alsa-utils para usar o microfone.")
    r=Recognizer()
    recorder=subprocess.Popen(["arecord","-q","-t","raw","-f","S16_LE","-r","16000","-c","1"],
                              stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    def emit(k,v): print(json.dumps({k:v},ensure_ascii=False),flush=True)
    deadline=time.monotonic()+18
    armed=0
    try:
        first=True
        while wake or time.monotonic()<deadline:
            if not select.select([recorder.stdout],[],[],.4)[0]: continue
            chunk=os.read(recorder.stdout.fileno(),8000)
            if not chunk: raise ValueError("O dispositivo de áudio encerrou a captura.")
            if first:
                emit("mic","ativação" if wake else "ativo")
                if not wake:dictation.cue(volume)
                first=False
            if armed and time.monotonic()>=armed:
                armed=0
                emit("mic","ativação")
            phrase=r.feed(chunk)
            if not phrase: continue
            if not wake:
                emit("texto",phrase)
                return
            command=wake_command(phrase,wake)
            if command is None and phrase.lower().strip(" .,!?") in {"abra","minimize","apenas o mascote","só o mascote","parar tudo","pare tudo","barra compacta"}:
                command=phrase
            if command=="":
                if dictation.ready():
                    followup=dictation.utterance(recorder.stdout,volume)
                    if followup:emit("texto",followup)
                    emit("mic","ativação")
                else:
                    armed=time.monotonic()+8
                    emit("mic","ativo")
                    dictation.cue(volume)
            elif command is not None or time.monotonic()<armed:
                emit("texto",command or phrase)
                armed=0
                emit("mic","ativação")
        final=r.finish()
        if final: emit("texto",final)
        else: raise ValueError("Nenhuma fala reconhecida em 18 segundos.")
    finally:
        recorder.terminate()
        recorder.wait(timeout=3)
        r.close()
