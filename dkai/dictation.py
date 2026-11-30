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
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from .voice_config import runtime,settings

def model_name():
    value=settings()["entrada"]["modelo"].strip()
    if value=="auto":
        calibration=runtime()/"asr-model"
        value=calibration.read_text().strip() if calibration.is_file() else "base"
    if value not in ("base","tiny"):raise ValueError("Escolha auto, base ou tiny em voz.ini.")
    return value

@lru_cache(maxsize=1)
def recognizer(name):
    from faster_whisper import WhisperModel
    return WhisperModel(str(runtime()/name),device="cpu",compute_type="int8",
                        cpu_threads=min(3,os.cpu_count() or 1),local_files_only=True)

def decode(audio,name=None):
    import numpy as np
    with wave.open(io.BytesIO(audio)) as wavfile:
        pcm=np.frombuffer(wavfile.readframes(wavfile.getnframes()),dtype="<i2").astype(np.float32)/32768
    model=recognizer(name or model_name())
    segments,_=model.transcribe(pcm,language="pt",vad_filter=True,beam_size=1,
                                hotwords="CPU, GPU, RAM, Linux, DK",without_timestamps=True,
                                vad_parameters={"min_silence_duration_ms":350,"speech_pad_ms":140},
                                temperature=0,condition_on_previous_text=False)
    parts=list(segments)
    if not parts or any(p.avg_logprob < -1.05 or p.no_speech_prob>.70 for p in parts):return ""
    text=" ".join(p.text.strip() for p in parts).strip()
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

def utterance(stream,volume,clean=None,announce=True):
    with VoiceDetector() as detector,ThreadPoolExecutor(max_workers=1) as decoder:
        return segment(stream,volume,detector,clean,announce,decoder)

def segment(stream,volume,detector,clean,announce,decoder):
    speculative=None
    running=None
    # 20 ms por quadro. O pré-roll mantém a primeira sílaba mesmo quando ela é fraca.
    lead=deque(maxlen=10)
    frames=bytearray()
    floor=80.0
    voiced=quiet=0
    deadline=time.monotonic()+18
    pending=bytearray()
    first=True
    silence=max(15,min(100,round(settings().getfloat("entrada","silencio")/.02)))
    while time.monotonic()<deadline:
        if not select.select([stream],[],[],.25)[0]:continue
        chunk=os.read(stream.fileno(),640-len(pending))
        if not chunk:raise ValueError("O dispositivo de áudio encerrou a captura.")
        if first:
            emit("mic","ativo")
            if announce:cue(volume)
            first=False
        pending.extend(chunk)
        while len(pending)>=640:
            frame=bytes(pending[:640]);del pending[:640]
            if clean:frame=clean(frame)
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
                if speculative is not None:speculative.cancel();speculative=None
                voiced+=1
                quiet=0
                if voiced==5:
                    emit("mic","fala")
                    deadline=time.monotonic()+25
            else:quiet+=1
            if voiced>=5 and quiet==7 and (running is None or running.done()):
                running=speculative=decoder.submit(decode,wav(frames))
            if quiet<silence and len(frames)<32000*24:continue
            if voiced>=5:
                emit("mic","transcrevendo")
                if quiet>8:del frames[-(quiet-8)*640:]
                return speculative.result() if speculative is not None else decode(wav(frames))
            frames.clear()
            quiet=voiced=0
    return None
