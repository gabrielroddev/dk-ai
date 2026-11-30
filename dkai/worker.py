"""Entradas privadas de subprocesso. JSON somente por stdin."""
import json
import os
import sys
import time
from .state import Store
from . import core

def main():
    s=Store()
    try:
        job=json.loads(sys.stdin.buffer.readline(2_000_000))
        op=job["op"]
        if op=="execute":
            time.sleep(min(4,max(0,int(job.get("delay",0)))))
            p=core.plan(s,job["text"])
            required=core.confirmation(s,p)
            if required and required!=job.get("consent"): raise core.Consent("A autorização mudou. Envie o pedido novamente.")
            print(json.dumps({"ok":True,"text":core.execute(s,job["text"],bool(required),job.get("history",[]),lambda part:print(json.dumps({"parte":part}),flush=True),lambda context:print(json.dumps({"contexto":context}),flush=True),job.get("codigo_local",False))},ensure_ascii=False))
        elif op=="listen":
            from .voice import listen
            listen(job.get("wake"),0 if s.pref("silent") else s.pref("volume"))
        elif op=="speak":
            from .speech import play
            from .voice_config import online_allowed
            play((json.loads(line) for line in sys.stdin.buffer),s.pref("volume"),online_allowed(s))
        else: raise ValueError("Operação desconhecida.")
    except Exception as e:
        print(json.dumps({"ok":False,"erro":str(e)[:1600] or type(e).__name__},ensure_ascii=False),flush=True)
        return 1
    finally: s.close()
    return 0

if __name__=="__main__":
    os.umask(0o077)
    sys.exit(main())
