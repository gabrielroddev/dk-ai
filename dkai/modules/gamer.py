"""Perfil econômico que modifica apenas o DK."""
import shutil
import psutil
from .. import system

def status():
    names={p.info["name"].lower() for p in psutil.process_iter(["name"]) if p.info["name"]}
    return "\n".join([f"Steam em execução: {'sim' if 'steam' in names else 'não detectada'}",
        f"Proton/Wine: {'detectado' if any('proton' in n or 'wine' in n for n in names) else 'não detectado'}",
        f"GameMode: {'instalado' if shutil.which('gamemoded') else 'ausente'}",
        f"MangoHud: {'instalado' if shutil.which('mangohud') else 'ausente'}",system.monitor()])

def change(store,on,game=False):
    if not on:
        store.set("gamer",False)
        return "Modo Gamer encerrado. As preferências de animação, IA e notificações voltaram a valer."
    store.set("gamer",True)
    msg="Modo Gamer ativo. IA, animações e notificações comuns do DK pausadas."
    if game:
        try: msg+="\n"+system.open_app("steam","steam://rungameid/108600")
        except (ValueError,RuntimeError) as err: msg+=f"\nAbertura do jogo pendente: {err}"
    return msg+"\n"+status()
