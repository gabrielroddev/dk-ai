"""Conversa falada com streaming e contingência local por falta de rede."""

import json
import os
import re
import socket
import ssl
import urllib.error
import urllib.request
from . import models
from .spoken import REACTIONS, sentences
from .local_session import LocalSession, reply
from .voice_config import runtime, settings, online_allowed

PROVIDERS = {
    "groq": ("https://api.groq.com/openai/v1/chat/completions", "GROQ_API_KEY"),
    "gemini": (
        "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "GEMINI_API_KEY",
    ),
}
PROMPT = """Você é DK. Converse em português do Brasil como um amigo, com frases curtas e tom caloroso.
Comece com uma reação breve e variada, como Certo, então..., Hmm, olha... ou Entendi, é assim...
Use interjeições com naturalidade. Responda em até duas frases, salvo pedido de detalhes.
Se o assunto for longo, dê uma parte curta e pergunte se a pessoa quer continuar.
Ao explicar um texto, diga o essencial com suas palavras, sem ler ou repetir o original.
Escreva somente o que deve ser falado. Nunca use listas, markdown, emojis, tabelas ou símbolos.
Escreva números, datas, valores e siglas como se fala. R$ 3,5 mil é três mil e quinhentos reais,
15:30 é três e meia da tarde, 84% é oitenta e quatro por cento e CPU é cê-pê-u."""


def history(db, chat_id):
    db.execute(
        "create table if not exists brain_turns(id integer primary key, chat integer not null, question text, answer text)"
    )
    rows = db.execute(
        "select question,answer from brain_turns where chat=? order by id desc limit 10", (chat_id,)
    ).fetchall()
    return [
        msg
        for question, answer in reversed(rows)
        for msg in ({"role": "user", "content": question}, {"role": "assistant", "content": answer})
    ]


def remember(db, chat_id, question, answer):
    with db:
        db.execute(
            "insert into brain_turns(chat,question,answer) values(?,?,?)",
            (chat_id, question, answer),
        )
        db.execute(
            "delete from brain_turns where chat=? and id not in (select id from brain_turns where chat=? order by id desc limit 10)",
            (chat_id, chat_id),
        )


def offline():
    for address in ("1.1.1.1", "2606:4700:4700::1111", "8.8.8.8"):
        try:
            with socket.create_connection((address, 443), timeout=0.8):
                return False
        except OSError:
            continue
    return True


def fallback(store, messages, on_text):
    model = runtime() / "llama-3b-q4.gguf"
    engine = LocalSession()
    try:
        base = models.assets(store)
        if not (base / "llama/llama-server").is_file():
            base = runtime()
        path = engine.prepare(base, model, context_size=8192)
        if not path:
            raise ValueError("Estou sem internet e o Llama três B ainda não está instalado.")
        return reply(path, messages, on_text)
    finally:
        engine.close()


def stream(response, on_text):
    parts = []
    finished = False
    for line in response:
        if not line.startswith(b"data:"):
            continue
        payload = line[5:].strip()
        if payload == b"[DONE]":
            finished = True
            break
        if not payload:
            continue
        event = json.loads(payload)
        if event.get("error"):
            raise ValueError("A resposta do provedor foi interrompida.")
        for choice in event.get("choices", [])[:1]:
            finished = finished or choice.get("finish_reason") in ("stop", "length")
            part = choice.get("delta", {}).get("content")
            if isinstance(part, str) and part:
                parts.append(part)
                if on_text:
                    on_text(part)
    if not finished:
        raise ValueError("A resposta do provedor foi interrompida.")
    if not parts:
        raise ValueError("O provedor não devolveu uma resposta falada.")
    return "".join(parts).strip()


class ReplyComplete(Exception):
    pass


def answer(store, prompt, history=(), on_text=None):
    if re.search(r"\b(detalh\w*|passo a passo|aprofund\w*|long[oa]|minucios\w*)\b", prompt, re.I):
        return generate(store, prompt, history, on_text)

    result = ""
    pending = ""
    count = 0

    def forward(part):
        nonlocal result, pending, count
        if not result:
            result = part
            if on_text:
                on_text(part)
            return
        combined = pending + part
        chunks, remainder = sentences(combined)
        end = 0
        for chunk in chunks:
            end = combined.index(chunk, end) + len(chunk)
            count += 1
            if count == 2:
                tail = combined[len(pending) : end]
                result += tail
                if tail and on_text:
                    on_text(tail)
                raise ReplyComplete
        result += part
        pending = remainder
        if on_text:
            on_text(part)

    try:
        return generate(store, prompt, history, forward)
    except ReplyComplete:
        return result.strip()


def generate(store, prompt, history, on_text):
    if store.pref("gamer"):
        raise ValueError("A conversa está pausada pelo modo Gamer.")
    cfg = settings()["cerebro"]
    provider = cfg["provedor"].strip().lower()
    if provider == "auto":
        provider = next((name for name, (_, key) in PROVIDERS.items() if os.getenv(key)), "groq")
    if provider not in PROVIDERS:
        raise ValueError("Escolha groq, gemini ou auto em voz.ini.")
    url, key = PROVIDERS[provider]
    turns = [
        m
        for m in history
        if m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)
    ][-20:]
    online = online_allowed(store)
    token = os.getenv(key)
    local = not (online and token)
    if local and not offline():
        if not online:
            raise ValueError("A conversa online está pausada em Modelos.")
        raise ValueError(f"Defina {key} para conversar com {provider.capitalize()}.")

    recent = [m["content"] for m in turns if m["role"] == "assistant"][-2:]
    preferred = (REACTIONS[2], *REACTIONS[:2]) if "expli" in prompt.casefold() else REACTIONS
    opening = next(r for r in preferred if not any(a.startswith(r + "…") for a in recent)) + "… "
    instruction = (
        PROMPT
        + f" A abertura «{opening.strip()}» já foi dita. Continue direto com o conteúdo, sem repetir a abertura."
    )
    messages = [
        {"role": "system", "content": instruction},
        *turns,
        {"role": "user", "content": prompt},
    ]
    if on_text:
        on_text(opening)
    if local:
        return opening + fallback(store, messages, on_text)
    body = {"model": cfg[provider], "messages": messages, "stream": True}
    if provider == "groq" and "gpt-oss" in cfg[provider]:
        body.update(reasoning_effort="low", max_completion_tokens=512, include_reasoning=False)
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
            "User-Agent": "DK-AI",
        },
    )
    try:
        response = urllib.request.build_opener(models.NoRedirect()).open(request, timeout=12)
    except urllib.error.HTTPError as error:
        raise ValueError(
            f"{provider.capitalize()} respondeu HTTP {error.code}. Confira a chave, o modelo ou a cota."
        ) from None
    except (urllib.error.URLError, OSError) as error:
        if not isinstance(getattr(error, "reason", error), ssl.SSLError) and offline():
            return opening + fallback(store, messages, on_text)
        raise ValueError("Não consegui conectar ao provedor de conversa.") from None
    with response:
        return opening + stream(response, on_text)
