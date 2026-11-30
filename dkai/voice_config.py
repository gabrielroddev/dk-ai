import configparser
import os
import sys
from pathlib import Path
from .state import data_dir


def settings():
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read(
        [Path(__file__).parent / "resources" / "voz.ini", runtime() / "voz.ini", config_file()],
        encoding="utf-8",
    )
    return cfg


def config_file():
    return Path(
        os.getenv("DKAI_VOICE_CONFIG")
        or Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config") / "dk-ai" / "voz.ini"
    )


def runtime():
    return Path(os.getenv("DKAI_VOICE_RUNTIME") or data_dir() / "fala")


def interpreter():
    python = runtime() / "venv/bin/python"
    return str(python) if python.is_file() else sys.executable


def online_allowed(store):
    return (
        not store.pref("offline")
        or not store.db.execute("select 1 from prefs where k='offline'").fetchone()
    )
