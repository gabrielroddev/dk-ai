"""Organização reversível de um nível, sem sobrescrever nomes existentes."""
import fcntl
import os
import stat
from contextlib import contextmanager
from pathlib import Path

GROUPS = {"Documentos":".pdf .doc .docx .odt .txt .md .xlsx .ods .csv",
          "Imagens":".png .jpg .jpeg .webp .gif .svg", "Áudio":".mp3 .ogg .wav .flac",
          "Vídeos":".mp4 .mkv .webm", "Pacotes":".zip .tar .gz .deb"}

@contextmanager
def directory(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try: yield fd
    finally: os.close(fd)

@contextmanager
def locked(store):
    with (store.base/"organizar.lock").open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        yield

def same_at(fd,name,dev,ino):
    try: s=os.stat(name,dir_fd=fd,follow_symlinks=False)
    except FileNotFoundError: return False
    return (s.st_dev,s.st_ino)==(dev,ino) and stat.S_ISREG(s.st_mode)

def organize(store, folder):
    root=store.path(folder,directory=True)
    moved=skipped=0
    with locked(store), directory(root) as parent:
        for name in sorted(os.listdir(parent))[:2000]:
            if name.startswith("."): continue
            group=next((k for k,v in GROUPS.items() if Path(name).suffix.lower() in v.split()),None)
            if not group: continue
            s=os.stat(name,dir_fd=parent,follow_symlinks=False)
            if not stat.S_ISREG(s.st_mode): continue
            try: os.mkdir(group,0o700,dir_fd=parent)
            except FileExistsError: pass
            try: dest=os.open(group,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=parent)
            except OSError:
                skipped+=1
                continue
            try:
                try: os.stat(name,dir_fd=dest,follow_symlinks=False)
                except FileNotFoundError: pass
                else:
                    skipped+=1
                    continue
                with store.db:
                    row=store.db.execute("insert into moves(src,dst,dev,ino) values(?,?,?,?)",
                           (str(root/name),str(root/group/name),s.st_dev,s.st_ino)).lastrowid
                try:
                    os.link(name,name,src_dir_fd=parent,dst_dir_fd=dest,follow_symlinks=False)
                except OSError:
                    with store.db: store.db.execute("delete from moves where id=?",(row,))
                    skipped+=1
                    continue
                if same_at(parent,name,s.st_dev,s.st_ino) and same_at(dest,name,s.st_dev,s.st_ino):
                    os.unlink(name,dir_fd=parent)
                    moved+=1
            finally: os.close(dest)
    return f"{moved} arquivo(s) organizado(s). {skipped} ignorado(s) por colisão ou incompatibilidade."

def undo(store):
    restored=held=0
    with locked(store):
        for row in list(store.db.execute("select * from moves order by id desc")):
            try:
                a,b=store.path(row["src"]),store.path(row["dst"])
                with directory(a.parent) as src, directory(b.parent) as dst:
                    dev,ino=row["dev"],row["ino"]
                    if same_at(dst,b.name,dev,ino):
                        if not same_at(src,a.name,dev,ino):
                            os.link(b.name,a.name,src_dir_fd=dst,dst_dir_fd=src,follow_symlinks=False)
                        if not same_at(src,a.name,dev,ino): raise ValueError("Conflito")
                        os.unlink(b.name,dir_fd=dst)
                        restored+=1
                    elif not same_at(src,a.name,dev,ino): raise ValueError("Arquivo mudou")
                with store.db: store.db.execute("delete from moves where id=?",(row["id"],))
            except (OSError, ValueError): held+=1
    return f"{restored} arquivo(s) restaurado(s). {held} registro(s) preservado(s) para revisão."
