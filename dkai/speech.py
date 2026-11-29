"""Síntese pt-BR via libespeak-ng e reprodução cancelável."""
import ctypes as C
import ctypes.util
import shutil
import subprocess
import tempfile
import wave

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

def speak(text,rate,volume):
    player=shutil.which("paplay") or shutil.which("aplay")
    if not player: raise ValueError("Reprodutor de áudio indisponível.")
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        synth(text,f.name,rate,volume)
        p=subprocess.run([player,f.name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=200)
        if p.returncode: raise ValueError("O dispositivo de saída não aceitou o áudio.")
