"""Reconhecimento Whisper opcional com segmentos curtos mantidos em RAM."""
import array
import io
import json
import os
import re
import select
import subprocess
import time
import wave
from pathlib import Path
from .state import data_dir

def directory():
    return Path(os.getenv("DKAI_WHISPER") or data_dir()/"ditado")

def ready():
    base=directory()
    return (base/"whisper-cli").is_file() and (base/"modelo.bin").is_file()

def decode(audio):
    base=directory()
    p=subprocess.run([str(base/"whisper-cli"),"-m",str(base/"modelo.bin"),"-t","3","-l","pt",
        "-nt","-np","-ng","-otxt","-bs","1","-bo","1","-f","-"],input=audio,capture_output=True,timeout=45)
    if p.returncode:raise ValueError("Falha no reconhecimento Whisper local.")
    return " ".join(p.stdout.decode(errors="replace").strip().split())

def wav(frames):
    b=io.BytesIO()
    with wave.open(b,"wb") as f:
        f.setparams((1,2,16000,0,"NONE",""));f.writeframes(frames)
    return b.getvalue()

def capture(wake=None):
    from collections import deque
    from .voice import wake_command
    from shutil import which
    if not which("arecord"):raise ValueError("Instale alsa-utils para capturar o microfone.")
    p=subprocess.Popen(["arecord","-q","-t","raw","-f","S16_LE","-r","16000","-c","1"],
                       stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    deadline=time.monotonic()+18;armed=0
    lead=deque(maxlen=4);frames=bytearray();quiet=0
    def emit(k,v):print(json.dumps({k:v},ensure_ascii=False),flush=True)
    try:
        emit("mic","ativo")
        while wake or time.monotonic()<deadline or frames:
            if not select.select([p.stdout],[],[],.25)[0]:
                if not wake and time.monotonic()>=deadline:break
                continue
            chunk=os.read(p.stdout.fileno(),3200)
            if not chunk:raise ValueError("O dispositivo de áudio encerrou a captura.")
            samples=array.array("h",chunk[:len(chunk)//2*2]);active=bool(samples) and sum(v*v for v in samples)>len(samples)*180**2
            if not frames and not active:
                lead.append(chunk);continue
            if not frames:
                frames.extend(b"".join(lead));lead.clear()
            frames.extend(chunk)
            quiet=0 if active else quiet+len(chunk)
            if quiet<24000 and len(frames)<32000*13:continue
            phrase=decode(wav(frames));frames.clear();quiet=0
            if not phrase:continue
            if not wake:emit("texto",phrase);return
            cmd=wake_command(phrase,wake)
            if cmd=="":armed=time.monotonic()+10
            elif cmd is not None or time.monotonic()<armed:
                emit("texto",cmd or phrase);armed=0
        raise ValueError("Nenhuma fala reconhecida em 18 segundos.")
    finally:
        p.terminate();p.wait(timeout=3)
