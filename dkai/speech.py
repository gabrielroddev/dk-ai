"""Síntese pt-BR via libespeak-ng e reprodução cancelável."""
import ctypes as C
import ctypes.util
import shutil
import subprocess
import tempfile
import wave
import os
from .state import data_dir

def synth(text,target,rate=0,volume=80):
    name=C.util.find_library("espeak-ng")
    if not name: raise ValueError("Instale libespeak-ng1.")
    lib=C.CDLL(name)
    hz=lib.espeak_Initialize(2,0,None,0)
    if hz<=0: raise ValueError("Não foi possível inicializar a síntese.")
    Callback=C.CFUNCTYPE(C.c_int,C.POINTER(C.c_short),C.c_int,C.c_void_p)
    try:
        with wave.open(str(target),"wb") as w:
            w.setparams((1,2,hz,0,"NONE",""))
            @Callback
            def accept(samples,count,events):
                if samples and count>0: w.writeframesraw(C.string_at(samples,count*2))
                return 0
            lib.espeak_SetSynthCallback(accept)
            if lib.espeak_SetVoiceByName(b"pt-br"): raise ValueError("Voz pt-BR indisponível.")
            lib.espeak_SetParameter(1,max(80,min(300,175+int(rate))),0)
            lib.espeak_SetParameter(2,max(0,min(100,int(volume))),0)
            buf=text[:3500].encode()+b"\0"
            if lib.espeak_Synth(buf,len(buf),0,1,0,1,None,None): raise ValueError("Falha na síntese.")
            lib.espeak_Synchronize()
    finally: lib.espeak_Terminate()

def faber_args(rate, volume):
    folder = data_dir() / "faber"
    python = folder / "venv/bin/python"
    model = folder / "faber.onnx"
    if not python.is_file() or not model.is_file():
        return None
    return [str(python), "-m", "piper", "-m", str(model),
            "--length-scale", str(175/max(80, min(300, 175+rate))),
            "--volume", str(max(0, min(volume,100))/100)]

def faber(text, target, rate, volume):
    args = faber_args(rate,volume)
    if not args:
        return False
    subprocess.run(args+["-f",str(target)], input=text[:3500], text=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=120, check=True,
                   env={**os.environ, "OPENBLAS_NUM_THREADS":"1", "OMP_NUM_THREADS":"2"})
    return True

def speak(text,rate,volume,voice="eSpeak NG"):
    player=shutil.which("paplay") or shutil.which("aplay")
    if not player: raise ValueError("Reprodutor de áudio indisponível.")
    args = faber_args(rate,volume) if voice=="Faber" else None
    if args:
        playback = ([player,"--raw","--rate=22050","--channels=1","--format=s16le","--latency-msec=80"]
                    if player.endswith("paplay") else [player,"-q","-t","raw","-r","22050","-c","1","-f","S16_LE"])
        with subprocess.Popen(playback,stdin=subprocess.PIPE,stderr=subprocess.DEVNULL) as sink:
            try:
                result = subprocess.run(args+["--output-raw"],input=text[:3500],text=True,
                    stdout=sink.stdin,stderr=subprocess.DEVNULL,timeout=120,
                    env={**os.environ,"OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"2"})
                sink.stdin.close()
                if sink.wait(timeout=200) or result.returncode:
                    raise ValueError("Falha na saída de voz. Confira o dispositivo de áudio do Mint.")
            finally:
                if sink.poll() is None:sink.kill()
        return
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        synth(text,f.name,rate,volume)
        p=subprocess.run([player,f.name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=200)
        if p.returncode: raise ValueError("O dispositivo de saída não aceitou o áudio.")
