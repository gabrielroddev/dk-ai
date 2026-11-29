"""Inferência sob demanda e consentimento por envio remoto."""
import json
import codecs
import re
import select
import time
from datetime import datetime
import os
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

SOURCES = {"OpenAI":"https://api.openai.com/v1","OpenRouter":"https://openrouter.ai/api/v1",
           "Groq":"https://api.groq.com/openai/v1","Gemini":"https://generativelanguage.googleapis.com/v1beta/openai"}

def endpoint(url):
    p=urlsplit(url)
    if p.scheme!="https" or not p.hostname or p.username or p.password or p.query or p.fragment:
        raise ValueError("Use uma URL HTTPS sem credenciais, consulta ou fragmento.")
    return url.rstrip("/")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args): return None

def post(url,body,token=None):
    headers={"Content-Type":"application/json"}
    if token: headers["Authorization"]="Bearer "+token
    req=urllib.request.Request(url,data=json.dumps(body).encode(),headers=headers,method="POST")
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    try:
        with opener.open(req,timeout=85) as r:
            raw=r.read(1_048_577)
        if len(raw)>1_048_576: raise ValueError("Resposta grande demais.")
        return json.loads(raw)
    except urllib.error.HTTPError as e: raise ValueError(f"O serviço respondeu HTTP {e.code}.") from None
    except urllib.error.URLError: raise ValueError("Serviço de IA inacessível. Confira o motor, o endereço e a conectividade.") from None

def secret(url, value=None):
    try:
        import gi
        gi.require_version("Secret","1")
        from gi.repository import Secret
        schema=Secret.Schema.new("br.dkai.Provedor",Secret.SchemaFlags.NONE,{"endpoint":Secret.SchemaAttributeType.STRING})
        attrs={"endpoint":endpoint(url)}
        if value is None: return Secret.password_lookup_sync(schema,attrs,None)
        if not value: return Secret.password_clear_sync(schema,attrs,None)
        return Secret.password_store_sync(schema,attrs,Secret.COLLECTION_DEFAULT,"DK AI · "+urlsplit(url).hostname,value,None)
    except Exception as err: raise ValueError("Não foi possível acessar o chaveiro da sessão.") from err

def instructions(store):
    return f"Hoje é {datetime.now().astimezone():%d/%m/%Y}. Admita quando faltar informação atual. Você é DK. Converse em português do Brasil. Responda diretamente à pergunta, como um colega. Use exemplos concretos quando ajudarem. Tom "+str(store.pref("tone"))[:80]+". Prefira uma resposta curta. Evite saudações repetidas e frases prontas. Use apenas fatos que conhece."

def assets(store):
    return Path(os.environ.get("DKAI_MODELS") or store.base/"modelos")

def code_question(text,following=False):
    technical=re.search(r"\b(python|javascript|typescript|java|rust|código|função|classe|algoritmo|traceback|sql|loop|compilador)\b",text,re.I)
    followup=re.match(r"^(?:e (?:se|com|para)|por qu[eê]|como (?:ele|ela|isso)|o que (?:ele|ela|acontece)|qual (?:a |seria a )?saída|nes[st][ea]|mostre|explique|pode explicar)\b",text,re.I)
    return bool(technical or (following and followup))

def model_file(base,coding):
    coder=base.parent/"codigo"/"coder-3b.gguf"
    return coder if coding and coder.is_file() else base/"qwen.gguf"

def completion(args, on_text):
    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    pieces = []
    deadline = time.monotonic() + 120
    with subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as proc:
        try:
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not select.select([proc.stdout], [], [], remaining)[0]:
                    raise ValueError("O modelo local excedeu o tempo disponível.")
                data = os.read(proc.stdout.fileno(), 4096)
                part = decoder.decode(data, final=not data)
                if part:
                    pieces.append(part)
                    if on_text:
                        on_text(part)
                if not data:
                    break
            if proc.wait(timeout=max(.1,deadline-time.monotonic())):
                raise ValueError("O motor llama.cpp falhou durante a geração.")
        finally:
            if proc.poll() is None:
                proc.kill()
    return "".join(pieces).replace("[end of text]", "").strip()

def local(store,prompt,history=(),on_text=None,coding=False):
    if store.pref("gamer"): raise ValueError("A IA está pausada pelo Modo Gamer.")
    previous=[m for m in history[-4:] if isinstance(m,dict) and m.get("role") in ("user","assistant") and isinstance(m.get("content"),str)]
    # Reserve espaço para a pergunta e para a resposta dentro da janela local.
    budget=max(1200,5300-min(len(prompt),4800))
    turns=[]
    for m in reversed(previous):
        content=m["content"][:min(2200,budget)]
        if content:turns.insert(0,{"role":m["role"],"content":content})
        budget-=len(content)
        if budget<=0:break
    if turns and turns[0]["role"]=="assistant":turns.pop(0)
    turns.append({"role":"user","content":prompt[:4800]})
    base=assets(store)
    model=model_file(base,coding or code_question(prompt))
    if store.pref("provider")!="ollama" and os.environ.get("DKAI_CHAT_SOCKET"):
        from .local_session import reply
        answer=reply(os.environ["DKAI_CHAT_SOCKET"],[{"role":"system","content":instructions(store)},*turns],on_text)
    elif store.pref("provider")!="ollama" and (base/"llama"/"llama-completion").is_file() and model.is_file():
        esc=lambda s:s.replace("<|","< |")
        msg="<|im_start|>system\n"+esc(instructions(store))+"<|im_end|>\n"
        for turn in turns:msg+="<|im_start|>"+turn["role"]+"\n"+esc(turn["content"])+"<|im_end|>\n"
        msg+="<|im_start|>assistant\n"
        with tempfile.NamedTemporaryFile("w",encoding="utf-8") as f:
            f.write(msg); f.flush()
            answer=completion([str(base/"llama"/"llama-completion"),"-m",str(model),"-f",f.name,
                "-t","3","-c","2048","-n","220","--temp","0.2","--no-warmup","--no-display-prompt","-no-cnv"],
                on_text)
    else:
        data=post("http://127.0.0.1:11434/api/chat",{"model":store.pref("model"),"messages":[
            {"role":"system","content":instructions(store)},*turns],
            "stream":False,"keep_alive":0,"options":{"num_ctx":2048,"num_predict":220,"num_thread":3}})
        answer=data["message"]["content"]
    if not isinstance(answer,str) or not answer.strip(): raise ValueError("Modelo retornou uma resposta vazia.")
    return answer.strip()

def remote(store,prompt):
    if store.pref("offline") or store.pref("gamer"): raise ValueError("Nuvem pausada nas preferências.")
    url=endpoint(store.pref("endpoint"))
    model=store.pref("remote_model").strip()
    if not model: raise ValueError("Informe o identificador do modelo remoto.")
    token=secret(url)
    if not token: raise ValueError("Cadastre a chave do provedor no chaveiro.")
    data=post(url+"/chat/completions",{"model":model,"messages":[
        {"role":"system","content":instructions(store)},{"role":"user","content":prompt[:6500]}]},token)
    msg=data["choices"][0]["message"]["content"]
    if not isinstance(msg,str) or not msg.strip(): raise ValueError("Resposta vazia do provedor.")
    return msg[:16000]
