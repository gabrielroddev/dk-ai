"""Servidor de conversa efêmero, acessível apenas por socket Unix privado."""
import http.client
import json
import os
import sys
import socket
import subprocess
import tempfile
import time
from pathlib import Path

class LocalSession:
    def __init__(self):
        self.folder = None
        self.process = None
        self.socket_path = None

    def prepare(self, base, model=None, context_size=2048):
        exe = base / "llama" / "llama-server"
        model = model or base / "qwen.gguf"
        if not exe.is_file() or not model.is_file():
            return None
        if self.process is not None and self.process.poll() is None and self.model==model and self.context_size==context_size:
            return str(self.socket_path)
        self.close()
        self.model = model
        self.context_size = context_size
        self.folder = tempfile.TemporaryDirectory(prefix="dk-chat-",dir="/tmp")
        self.socket_path = Path(self.folder.name) / "chat.sock"
        try:
            self.process = subprocess.Popen(
                [sys.executable, str(Path(__file__).resolve()), str(os.getpid()), str(exe), "-m", str(model), "--host", str(self.socket_path),
                 "-t","3","-c",str(context_size),"-np","1","--no-warmup","--no-webui","--sleep-idle-seconds","180"],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            self.close()
            return None
        return str(self.socket_path)

    def close(self):
        if self.process is not None:
            if self.process.poll() is None:self.process.kill()
            self.process.wait(timeout=2)
            self.process = None
        if self.folder is not None:
            self.folder.cleanup()
            self.folder = None

class UnixHTTP(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__("localhost", timeout=85)
        self.path = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)

def reply(path, messages, on_text):
    end = time.monotonic()+30
    body=json.dumps({"messages":messages,"stream":True,"cache_prompt":True,"temperature":0.2,"max_tokens":220})
    while True:
        conn=UnixHTTP(path)
        try:
            conn.request("POST","/v1/chat/completions",body,{"Content-Type":"application/json"})
            response=conn.getresponse()
            if response.status==200:
                parts=[]
                for line in response:
                    if not line.startswith(b"data:"):continue
                    payload=line[5:].strip()
                    if payload==b"[DONE]":break
                    part=json.loads(payload)["choices"][0].get("delta",{}).get("content") or ""
                    if part:
                        parts.append(part)
                        if on_text:on_text(part)
                return "".join(parts).strip()
            if response.status!=503:
                raise ValueError(f"Motor local respondeu HTTP {response.status}.")
        except (ConnectionRefusedError,FileNotFoundError):
            pass
        finally:
            conn.close()
        if time.monotonic()>=end:raise ValueError("O motor local demorou para iniciar. Tente novamente.")
        time.sleep(.12)

if __name__=="__main__":
    # Associe o processo à GUI mesmo em caso de encerramento abrupto do desktop.
    import ctypes
    import signal
    if ctypes.CDLL(None).prctl(1,signal.SIGTERM,0,0,0)!=0 or os.getppid()!=int(sys.argv[1]):
        raise SystemExit(1)
    os.execv(sys.argv[2],sys.argv[2:])
