"""Produção de áudio em paralelo com a reprodução, em uma única saída PCM."""

import asyncio
import os
import queue
import shutil
import subprocess
import threading
import tempfile
from .spoken import normalize, REACTIONS
from .state import data_dir
from .voice_config import settings, runtime

RATE = 22050


def piper(text):
    folder = data_dir() / "faber"
    exe, model = folder / "venv/bin/python", folder / "faber.onnx"
    if not exe.is_file() or not model.is_file():
        raise ValueError("A voz Faber precisa estar instalada para falar offline.")
    cmd = [
        str(exe),
        "-m",
        "piper",
        "-m",
        str(model),
        "--length-scale",
        "1.12",
        "--noise-scale",
        "0.667",
        "--noise-w",
        "0.8",
        "--output-raw",
    ]
    with subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={**os.environ, "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "2"},
    ) as proc:
        proc.stdin.write((text + "\n").encode())
        proc.stdin.close()
        while chunk := proc.stdout.read1(8192):
            yield chunk
        if proc.wait():
            raise ValueError("A voz Faber não conseguiu gerar o áudio.")


async def edge(text, voice, rate, emit, on_word=None):
    import av
    import edge_tts

    decoder = av.CodecContext.create("mp3", "r")
    converter = av.AudioResampler(format="s16", layout="mono", rate=RATE)

    def output(packets):
        for packet in packets:
            for frame in decoder.decode(packet):
                for pcm in converter.resample(frame):
                    emit(bytes(pcm.planes[0])[: pcm.samples * 2])

    comm = edge_tts.Communicate(
        text, voice, rate=rate, connect_timeout=3, receive_timeout=6, boundary="WordBoundary"
    )

    async def receive():
        async for part in comm.stream():
            if part["type"] == "audio":
                output(decoder.parse(part["data"]))
            elif part["type"] == "WordBoundary" and on_word:
                on_word(part["text"], (part["offset"] + part["duration"]) / 10_000_000)
        output(decoder.parse(b""))
        for pcm in converter.resample(None):
            emit(bytes(pcm.planes[0])[: pcm.samples * 2])

    await asyncio.wait_for(receive(), timeout=30)


def reaction_file(text, voice, rate):
    words = text.casefold().strip(" .,…!?")
    for index, reaction in enumerate(REACTIONS):
        if words == reaction.casefold():
            return runtime() / "reacoes" / f"{voice}-{rate}-{index}.pcm"
    return None


async def prepare_reactions(online=True):
    voice, rate = voice_settings()
    for phrase in REACTIONS:
        path = (
            reaction_file(phrase, voice, rate) if online else reaction_file(phrase, "faber", "1.12")
        )
        if path.is_file():
            continue
        path.parent.mkdir(exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent) as f:
            if online:
                await edge(phrase + "…", voice, rate, f.write)
            else:
                for block in piper(phrase + "…"):
                    f.write(block)
            if f.tell() < 2048:
                raise ValueError("O serviço não gerou áudio para a reação.")
            f.flush()
            try:
                os.link(f.name, path)
            except FileExistsError:
                pass


def voice_settings():
    cfg = settings()["saida"]
    voice, rate = cfg["voz"], cfg["taxa"]
    if voice not in ("pt-BR-FranciscaNeural", "pt-BR-AntonioNeural"):
        raise ValueError("Escolha FranciscaNeural ou AntonioNeural em voz.ini.")
    if not rate.endswith("%") or not -30 <= int(rate[:-1]) <= 0:
        raise ValueError("Use uma taxa de voz entre -30% e 0%.")
    return voice, rate


def generate(lines, online, emit):
    from .brain import offline

    voice, rate = voice_settings()
    online = online and not offline()
    for raw in lines:
        text = normalize(raw)
        if not text:
            continue
        remaining = text
        cached = (
            reaction_file(text, voice, rate) if online else reaction_file(text, "faber", "1.12")
        )
        if cached and cached.is_file():
            emit(cached.read_bytes())
            remaining = ""
        elif online:
            size = 0
            boundaries = []

            def send(block):
                nonlocal size
                size += len(block)
                emit(block)

            def word(value, end):
                start = boundaries[-1][1] if boundaries else 0
                pos = text.casefold().find(value.casefold(), start)
                if pos >= 0:
                    boundaries.append((end, pos + len(value)))

            try:
                from edge_tts.exceptions import EdgeTTSException

                try:
                    asyncio.run(edge(text, voice, rate, send, word))
                except EdgeTTSException as error:
                    raise OSError("A conexão da voz foi interrompida.") from error
                remaining = ""
            except (
                OSError,
                RuntimeError,
                ValueError,
                ImportError,
                asyncio.TimeoutError,
            ):
                online = False
                offset = max(
                    (pos for end, pos in boundaries if end <= size / (RATE * 2)), default=0
                )
                remaining = text[offset:].lstrip(" ,.")
        if any(c.isalnum() for c in remaining):
            for block in piper(remaining):
                emit(block)
        pause = (
            0.28
            if text.endswith(("...", "…"))
            else 0.12
            if text.endswith((".", "!", "?"))
            else 0.055
        )
        emit(bytes(2 * round(RATE * pause)))


def play(lines, volume, online=True):
    player = shutil.which("paplay") or shutil.which("aplay")
    if not player:
        raise ValueError("Saída de áudio indisponível.")
    volume = max(0, min(100, volume))
    blocks = queue.Queue(maxsize=80)

    def produce():
        try:
            generate(lines, online, blocks.put)
        except Exception as error:
            blocks.put(error)
        finally:
            blocks.put(None)

    threading.Thread(target=produce, daemon=True).start()
    cmd = (
        [
            player,
            "--raw",
            f"--rate={RATE}",
            "--channels=1",
            "--format=s16le",
            "--latency-msec=50",
            f"--volume={round(65536 * volume / 100)}",
        ]
        if player.endswith("paplay")
        else [player, "-q", "-t", "raw", "-r", str(RATE), "-c", "1", "-f", "S16_LE"]
    )
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL) as sink:
        while (block := blocks.get()) is not None:
            if isinstance(block, Exception):
                raise block
            if not player.endswith("paplay") and volume != 100:
                import array

                samples = array.array("h", block)
                block = array.array("h", (round(v * volume / 100) for v in samples)).tobytes()
            sink.stdin.write(block)
            sink.stdin.flush()
        sink.stdin.close()
        if sink.wait():
            raise ValueError("Confira o dispositivo de saída de áudio.")


if __name__ == "__main__":
    asyncio.run(prepare_reactions(online=False))
    asyncio.run(prepare_reactions())
