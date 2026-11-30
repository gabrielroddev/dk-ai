#!/usr/bin/python3
import fcntl
import hashlib
import os
import time
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ASR = {
    "base": "d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9",
    "tiny": "dcb76c6586fc06cbdac6dd21f14cfd129cc4cdd9dce19bf4ffa62e59cbe6e6d1",
}


def sha256(stream):
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(block)
    return digest.hexdigest()


def install_file(repo, name, dest, digest=None):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file():
        if digest:
            with dest.open("rb") as src:
                if sha256(src) != digest:
                    raise ValueError(f"Modelo divergente em {dest}.")
        return
    with tempfile.NamedTemporaryFile(dir=dest.parent) as tmp:
        url = f"https://huggingface.co/{repo}/resolve/main/{name}?download=true"
        with urllib.request.urlopen(url, timeout=90) as src:
            shutil.copyfileobj(src, tmp, 1024 * 1024)
        tmp.flush()
        tmp.seek(0)
        if digest and sha256(tmp) != digest:
            raise ValueError(f"Download inválido: {name}.")
        os.link(tmp.name, dest)


def calibrate(dest):
    import numpy as np
    from dkai import dictation
    from dkai.speech import piper, RATE

    phrase = "Que dia da semana é hoje"
    samples = np.frombuffer(b"".join(piper(phrase + "?")), dtype="<i2")
    pcm = np.interp(
        np.arange(0, len(samples), RATE / 16000), np.arange(len(samples)), samples
    ).astype("<i2")
    audio = dictation.wav(pcm.tobytes())
    observations = {}
    for size in ("base", "tiny"):
        dictation.decode(audio, size)
        start = time.monotonic()
        heard = dictation.decode(audio, size).strip(" .?!").casefold()
        observations[size] = (time.monotonic() - start, heard)
    base, _ = observations["base"]
    tiny, heard = observations["tiny"]
    name = "tiny" if base > 1.4 and tiny < base and heard == phrase.casefold() else "base"
    with tempfile.NamedTemporaryFile(mode="w", dir=dest) as tmp:
        tmp.write(name + "\n")
        tmp.flush()
        try:
            os.link(tmp.name, dest / "asr-model")
        except FileExistsError:
            pass


def main():
    scripts = Path(__file__).resolve().parent
    base = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share") / "dk-ai"
    dest = base / "fala"
    dest.mkdir(parents=True, exist_ok=True)
    if sys.argv[1:] == ["--calibrar"]:
        sys.path.insert(0, str(scripts.parent))
        return calibrate(dest)
    with (base / "instalacao.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        env = dest / "venv"
        if not (env / "bin/python").is_file():
            subprocess.run(
                [sys.executable, "-m", "venv", "--system-site-packages", env], check=True
            )
        subprocess.run(
            [
                env / "bin/python",
                "-m",
                "pip",
                "install",
                "faster-whisper==1.2.1",
                "edge-tts==7.4.1",
                "num2words==0.5.14",
            ],
            check=True,
        )
        for size, digest in ASR.items():
            for name in ("config.json", "vocabulary.txt", "tokenizer.json", "model.bin"):
                install_file(
                    "Systran/faster-whisper-" + size,
                    name,
                    dest / size / name,
                    digest if name == "model.bin" else None,
                )
        install_file(
            "bartowski/Llama-3.2-3B-Instruct-GGUF",
            "Llama-3.2-3B-Instruct-Q4_K_M.gguf",
            dest / "llama-3b-q4.gguf",
            "6c1a2b41161032677be168d354123594c0e6e67d2b9227c84f296ad037c728ff",
        )
        if not any((path / "llama/llama-server").is_file() for path in (base / "modelos", dest)):
            from runtime import engine

            with tempfile.TemporaryDirectory(dir=dest) as folder:
                stage = Path(folder)
                engine(stage, stage, None)
                (stage / "llama").rename(dest / "llama")
        if not (dest / "voz.ini").exists():
            shutil.copyfile(
                Path(__file__).resolve().parents[1] / "dkai/resources/voz.ini", dest / "voz.ini"
            )
    if not (base / "faber/faber.onnx").is_file():
        subprocess.run(["bash", scripts / "instalar-faber.sh"], check=True)
    subprocess.run([env / "bin/python", "-m", "dkai.speech"], cwd=scripts.parent, check=False)
    if not (dest / "asr-model").is_file():
        subprocess.run([env / "bin/python", __file__, "--calibrar"], check=True)
    if not (base / "voz/libvosk.so").is_file():
        subprocess.run(["bash", scripts / "instalar-voz.sh"], check=True)


if __name__ == "__main__":
    os.umask(0o077)
    main()
