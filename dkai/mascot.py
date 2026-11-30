"""Mascote vetorial animado com cache limitado de quadros."""
from functools import lru_cache
from pathlib import Path
import gi
gi.require_version("Gtk","3.0")
from gi.repository import GdkPixbuf,Gtk
ASSETS=Path(__file__).resolve().parent/"resources"
STATES=("sentar","dormir","acordar","caminhar","correr","escutar","falar","pensar","piscar","bocejar","feliz","curioso","preocupado","carinho","comemorar","alerta","gamer","developer")

@lru_cache(maxsize=96)
def frame(state,phase,size):
    poses={"escutar":"escutar","pensar":"pensar","dormir":"dormir","piscar":"piscar",
           "curioso":"pensar","developer":"pensar","gamer":"escutar","preocupado":"escutar",
           "feliz":"feliz","carinho":"feliz","comemorar":"feliz","alerta":"escutar"}
    pose=poses.get(state)
    if state in ("falar","bocejar"):pose="falar-1" if phase%4<2 else "falar-2"
    elif state in ("sentar","acordar","caminhar","correr") and phase==7:pose="piscar"
    asset=ASSETS/"cat"/(pose+".svg") if pose else ASSETS/"dk-ai.svg"
    pixels=GdkPixbuf.Pixbuf.new_from_file(str(asset))
    return pixels.scale_simple(size,round(size*18/20),GdkPixbuf.InterpType.NEAREST)

class Cat(Gtk.Image):
    def __init__(self,size=150):
        super().__init__()
        self.size,self.state,self.phase=size,"sentar",0
        self.tick(False)
    def tick(self,animate):
        self.phase=(self.phase+1)%8 if animate else 0
        self.set_from_pixbuf(frame(self.state,self.phase,self.size))
