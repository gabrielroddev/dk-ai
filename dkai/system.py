"""Observações locais e integrações com o desktop."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
import psutil
from .state import data_dir

def binary(name):
    candidate=data_dir()/"ferramentas"/"bin"/name
    return shutil.which(name) or (str(candidate) if name in ("tesseract","xdotool") and candidate.is_file() else None)

def run(args, timeout=12):
    program=binary(args[0])
    if not program:
        raise ValueError(f"Instale a ferramenta {args[0]} para usar esta função.")
    env={**os.environ, "LC_ALL":"C.UTF-8"}
    if Path(program).parent == data_dir()/"ferramentas"/"bin":
        env.update(LD_LIBRARY_PATH=str(data_dir()/"ferramentas"/"lib"),TESSDATA_PREFIX=str(data_dir()/"ferramentas"/"tessdata"))
    p = subprocess.run([program,*args[1:]], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       timeout=timeout, env=env)
    if p.returncode:
        raise ValueError(f"{args[0]} retornou {p.returncode}. " + p.stderr.decode(errors="replace").strip()[:200])
    return p.stdout.decode(errors="replace").strip()

def session():
    return os.environ.get("XDG_SESSION_TYPE","indefinido").lower()

def x11():
    if session() != "x11" or not os.getenv("DISPLAY"):
        raise ValueError("Esta integração exige uma sessão X11 ativa.")

def memory():
    m = psutil.virtual_memory()
    return f"RAM em uso: {(m.total-m.available)/2**30:.2f} de {m.total/2**30:.2f} GiB ({m.percent:g}%)."

def monitor():
    d = psutil.disk_usage(str(Path.home()))
    sensors = psutil.sensors_temperatures() or {}
    temps = [f"{p.label or k} {p.current:.0f} °C" for k,v in sensors.items() for p in v if 0 < p.current < 150]
    return "\n".join([memory(), f"CPU: {psutil.cpu_percent(.15):g}% · {psutil.cpu_count()} CPUs lógicas",
                      f"Disco: {d.free/2**30:.1f} GiB livres de {d.total/2**30:.1f} GiB",
                      "Temperatura: "+(", ".join(temps[:4]) or "sensor indisponível")])

def environment():
    import platform
    cpu = next((l.partition(":")[2].strip() for l in Path("/proc/cpuinfo").read_text().splitlines() if l.startswith("model name")), platform.machine())
    drivers = sorted({p.resolve().name for g in ("/sys/class/drm/card*/device/driver","/sys/class/net/*/device/driver") for p in __import__("glob").glob(g) for p in [Path(p)]})
    packages = ["gtk-launch","arecord","spd-say","pactl","wmctrl","xdotool","tesseract","ollama","steam","code","git","clamscan","ss","gamemoded","mangohud"]
    return "\n".join([platform.freedesktop_os_release().get("PRETTY_NAME","Linux"),cpu,
        f"{os.getenv('XDG_CURRENT_DESKTOP','Desktop desconhecido')} · {session()} · {platform.machine()}",
        "Drivers: "+(", ".join(drivers) or "indisponíveis"),monitor(),
        "Disponíveis: "+", ".join(x for x in packages if binary(x)),
        "Ausentes: "+", ".join(x for x in packages if not binary(x))])

def apps():
    from gi.repository import Gio
    candidates = {"steam":["steam.desktop","com.valvesoftware.Steam.desktop"],
        "editor":["com.vscodium.codium.desktop","com.microsoft.VSCode.desktop","codium.desktop","code.desktop","org.gnome.TextEditor.desktop","org.xfce.mousepad.desktop","xed.desktop"],
        "arquivos":["thunar.desktop","nemo.desktop","caja.desktop"]}
    installed={app.get_id():app for app in Gio.AppInfo.get_all()}
    return {key:next((installed[n] for n in names if n in installed),None) for key,names in candidates.items()}

def open_app(key, uri=None):
    if not (os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY")):
        raise ValueError("Abra o DK na sessão gráfica.")
    import gi
    gi.require_version("Gtk","3.0")
    from gi.repository import Gtk,Gdk
    Gtk.init_check()
    display=Gdk.Display.get_default()
    if not display:
        raise ValueError("O servidor gráfico não está acessível.")
    app=apps().get(key)
    if not app:
        raise ValueError("Aplicativo não encontrado no menu do sistema.")
    if not app.launch_uris([uri] if uri else [],display.get_app_launch_context()):
        raise ValueError("O desktop recusou a abertura.")
    return "O desktop aceitou a solicitação para abrir "+app.get_display_name()+"."

def volume(level):
    if not 0 <= level <= 100: raise ValueError("Volume entre 0 e 100.")
    run(["pactl","set-sink-volume","@DEFAULT_SINK@",f"{level}%"])
    actual = run(["pactl","get-sink-volume","@DEFAULT_SINK@"])
    return "Volume lido no dispositivo: "+", ".join(dict.fromkeys(re.findall(r"\d+%",actual)))

def type_text(body):
    x11()
    if not body or len(body)>2000 or any(ord(c)<32 for c in body):
        raise ValueError("Forneça uma linha de texto de até 2.000 caracteres.")
    win=run(["xdotool","getactivewindow"])
    if not win.isdecimal(): raise ValueError("Janela inválida.")
    # Somente editores de texto simples; o foco é conferido antes e depois da digitação.
    cls=run(["xprop","-id",win,"WM_CLASS"]).lower()
    if not any(v in cls for v in ('"mousepad"','"xed"','"gedit"','"org.gnome.texteditor"','"pluma"')):
        raise ValueError("Foque um editor de texto simples (Mousepad, Xed, Gedit ou Pluma).")
    if run(["xdotool","getactivewindow"])!=win:raise ValueError("A janela ativa mudou. Tente novamente.")
    run(["xdotool","type","--clearmodifiers","--delay","1","--",body],25)
    if run(["xdotool","getactivewindow"])!=win:raise ValueError("O foco mudou durante a digitação. Confira o editor.")
    return "Evento de digitação enviado ao editor selecionado."

def screen():
    x11()
    if not binary("tesseract"): raise ValueError("Instale tesseract-ocr e tesseract-ocr-por.")
    import gi
    gi.require_version("Gtk","3.0")
    from gi.repository import Gtk,Gdk
    Gtk.init_check()
    import tempfile
    root=Gdk.get_default_root_window()
    if not root: raise ValueError("Sem acesso à tela.")
    pix=Gdk.pixbuf_get_from_window(root,0,0,root.get_width(),root.get_height())
    if not pix: raise ValueError("A captura falhou.")
    with tempfile.TemporaryDirectory() as folder:
        f=str(Path(folder)/"tela.png")
        pix.savev(f,"png",[],[])
        txt=run(["tesseract",f,"stdout","-l","por"],35)
    return txt[:8000] or "Nenhum texto reconhecido nesta captura."

def updates():
    return run(["apt","list","--upgradable"],20)[:5000] or "Lista vazia."
