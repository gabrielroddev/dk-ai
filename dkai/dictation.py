"""Reconhecimento Whisper opcional com segmentos curtos mantidos em RAM."""
import array
import ctypes
import io
import json
import os
import math
import re
import select
import subprocess
import time
import wave
from collections import deque
from shutil import which
from pathlib import Path
from .state import data_dir

def directory():
    return Path(os.getenv("DKAI_WHISPER") or data_dir()/"ditado")

def ready():
    base=directory()
    return (base/"whisper-cli").is_file() and (base/"modelo.bin").is_file()

def decode(audio):
    base=directory()
    with wave.open(io.BytesIO(audio)) as recording:
        seconds = recording.getnframes() / recording.getframerate()
    context = min(1500,max(320,math.ceil((seconds+2)*50)))
    p=subprocess.run([str(base/"whisper-cli"),"-m",str(base/"modelo.bin"),"-t","3","-l","pt",
        "--prompt","DK, GitHub, Linux Mint, Python, SQLite, YouTube.","-ac",str(context),"-nt","-np","-ng","-otxt","-bs","1","-bo","1","-f","-"],input=audio,capture_output=True,timeout=45)
    if p.returncode:raise ValueError("Falha no reconhecimento Whisper local.")
    text=" ".join(p.stdout.decode(errors="replace").strip().split())
    return re.sub(r"^esquise\b","Pesquise",text,flags=re.I)

def wav(frames):
    b=io.BytesIO()
    with wave.open(b,"wb") as f:
        f.setparams((1,2,16000,0,"NONE",""));f.writeframes(frames)
    return b.getvalue()

def emit(k,v):
    print(json.dumps({k:v},ensure_ascii=False),flush=True)

def cue(volume):
    player=which("paplay") or which("aplay")
    if not player or volume<=0:return
    samples=array.array("h")
    for i in range(1440):
        envelope=math.sin(math.pi*i/1440)**2
        samples.append(round(4400*volume/100*envelope*math.sin(2*math.pi*740*i/16000)))
    try:
        subprocess.run([player] if player.endswith("paplay") else [player,"-q"],
                       input=wav(samples.tobytes()),timeout=1,stderr=subprocess.DEVNULL)
    except (OSError,subprocess.TimeoutExpired):
        pass

class VoiceDetector:
    """VAD do WebRTC disponível no Mint. Em outras instalações, usa o nível do áudio."""
    def __enter__(self):
        self.handle=None
        try:
            lib=ctypes.CDLL("libwebrtc_audio_processing.so.1")
            lib.WebRtcVad_Create.restype=ctypes.c_void_p
            lib.WebRtcVad_Init.argtypes=[ctypes.c_void_p]
            lib.WebRtcVad_set_mode.argtypes=[ctypes.c_void_p,ctypes.c_int]
            lib.WebRtcVad_Process.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_size_t]
            lib.WebRtcVad_Free.argtypes=[ctypes.c_void_p]
            lib.WebRtcVad_Free.restype=None
            handle=lib.WebRtcVad_Create()
            if handle and lib.WebRtcVad_Init(handle)==0 and lib.WebRtcVad_set_mode(handle,2)==0:
                self.lib,self.handle=lib,handle
            elif handle:lib.WebRtcVad_Free(handle)
        except (OSError,AttributeError):
            pass
        return self

    def active(self,frame,rms,floor):
        if self.handle:
            result=self.lib.WebRtcVad_Process(self.handle,16000,frame,320)
            if result>=0:return bool(result) and rms>80
        return rms>max(150,2.6*floor)

    def __exit__(self,*_):
        if self.handle:self.lib.WebRtcVad_Free(self.handle)

def utterance(stream,volume):
    with VoiceDetector() as detector:
        return segment(stream,volume,detector)

def segment(stream,volume,detector):
    # 20 ms por quadro. O pré-roll mantém a primeira sílaba mesmo quando ela é fraca.
    lead=deque(maxlen=10)
    frames=bytearray()
    floor=80.0
    voiced=quiet=0
    deadline=time.monotonic()+18
    pending=bytearray()
    first=True
    while time.monotonic()<deadline:
        if not select.select([stream],[],[],.25)[0]:continue
        chunk=os.read(stream.fileno(),3200)
        if not chunk:raise ValueError("O dispositivo de áudio encerrou a captura.")
        if first:
            emit("mic","ativo")
            cue(volume)
            first=False
        pending.extend(chunk)
        while len(pending)>=640:
            frame=bytes(pending[:640]);del pending[:640]
            samples=array.array("h",frame)
            rms=math.sqrt(sum(v*v for v in samples)/len(samples))
            active=detector.active(frame,rms,floor)
            if not active and not frames:
                floor=.94*floor+.06*rms
                lead.append(frame)
                continue
            if not frames:
                frames.extend(b"".join(lead));lead.clear()
            frames.extend(frame)
            if active:
                voiced+=1
                quiet=0
                if voiced==7:
                    emit("mic","fala")
                    deadline=time.monotonic()+25
            else:quiet+=1
            if quiet<40 and len(frames)<32000*24:continue
            if voiced>=7:
                emit("mic","transcrevendo")
                if quiet>8:del frames[-(quiet-8)*640:]
                return decode(wav(frames))
            frames.clear()
            quiet=voiced=0
    return ""

def capture(volume=80):
    if not which("arecord"):raise ValueError("Instale alsa-utils para capturar o microfone.")
    with subprocess.Popen(["arecord","-q","-t","raw","-f","S16_LE","-r","16000","-c","1"],
                          stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as recorder:
        try:
            text=utterance(recorder.stdout,volume)
            if not text:raise ValueError("Não ouvi a pergunta. Toque em Falar para tentar de novo.")
            emit("texto",text)
        finally:
            recorder.kill()
