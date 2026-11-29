"""Estado local e preferências do proprietário."""
import json
import os
import sqlite3
from pathlib import Path
from datetime import datetime

DEFAULTS = {
    "name": "", "theme": "claro", "silent": False, "tts": True, "voice": "Faber", "cloud_chat": False, "wake_start": False, "speed": 0,
    "volume": 80, "wake": "ei dk", "animations": True, "above": False, "size": 140,
    "gamer": False, "provider": "local", "model": "qwen2.5:0.5b",
    "endpoint": "https://api.openai.com/v1", "remote_model": "", "tone": "amigável e objetivo",
    "offline": True, "transcripts": False, "notify": True, "compact": False,
}
def data_dir():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home()/".local/share")/"dk-ai"

def now():
    return datetime.now().isoformat(timespec="seconds")

class Store:
    def __init__(self):
        self.base = data_dir()
        self.base.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.folder = self.base/"Arquivos"
        self.folder.mkdir(exist_ok=True, mode=0o700)
        self.db = sqlite3.connect(self.base/"estado.sqlite3", timeout=5)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS prefs(k TEXT PRIMARY KEY, v TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS roots(path TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY, kind TEXT, body TEXT,
            due TEXT, done INTEGER DEFAULT 0, notified INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS log(id INTEGER PRIMARY KEY, stamp TEXT, tool TEXT, status TEXT);
        CREATE TABLE IF NOT EXISTS moves(id INTEGER PRIMARY KEY, src TEXT, dst TEXT, dev INTEGER, ino INTEGER);
        CREATE TABLE IF NOT EXISTS extensions(name TEXT PRIMARY KEY, manifest TEXT, active INTEGER DEFAULT 0);
        """)
        self.db.commit()

    def pref(self, key):
        row = self.db.execute("select v from prefs where k=?", (key,)).fetchone()
        return json.loads(row[0]) if row else DEFAULTS.get(key, False)

    def set(self, key, value):
        with self.db:
            self.db.execute("insert or replace into prefs values(?,?)", (key,json.dumps(value,ensure_ascii=False)))

    def roots(self):
        return [self.folder.resolve()] + [Path(r[0]) for r in self.db.execute("select path from roots")]

    def permit(self, path):
        path = Path(path).expanduser().resolve(strict=True)
        if not path.is_dir() or path in (Path("/"),Path.home(), self.base):
            raise ValueError("Escolha uma subpasta de documentos ou de um projeto.")
        with self.db:
            self.db.execute("insert or ignore into roots values(?)", (str(path),))

    def path(self, name, directory=False):
        p = Path(name).expanduser()
        if not p.is_absolute():
            p = self.folder/p
        if p.is_symlink() or any(a.is_symlink() for a in p.parents):
            raise ValueError("Escolha um caminho sem links simbólicos.")
        p = p.resolve()
        if not any(p.is_relative_to(r) for r in self.roots()):
            raise ValueError("Autorize essa pasta em Permissões.")
        if p.is_relative_to(self.base) and not p.is_relative_to(self.folder):
            raise ValueError("O estado interno do DK é reservado.")
        if directory and not p.is_dir():
            raise ValueError("A pasta não existe.")
        return p

    def add(self, kind, body, due=None):
        if not body.strip() or len(body)>12000:
            raise ValueError("Use um texto entre 1 e 12.000 caracteres.")
        with self.db:
            return self.db.execute("insert into items(kind,body,due) values(?,?,?)",
                                   (kind,body.strip(),due)).lastrowid

    def items(self, kind, search=""):
        return list(self.db.execute("select * from items where kind=? and instr(lower(body),lower(?))>0 order by done, coalesce(due,'9999'),id desc limit 250",(kind,search)))

    def activity(self, tool, status):
        with self.db:
            self.db.execute("insert into log(stamp,tool,status) values(?,?,?)",(now(),tool,status))
            self.db.execute("delete from log where id <= (select max(id)-500 from log)")

    def close(self):
        self.db.close()
