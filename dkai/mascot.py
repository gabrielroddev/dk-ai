"""Mascote vetorial animado com cache limitado de quadros."""
import math
from functools import lru_cache
from pathlib import Path
import gi
gi.require_version("Gtk","3.0")
from gi.repository import GdkPixbuf,Gtk
ASSETS=Path(__file__).resolve().parent/"resources"
STATES=("sentar","dormir","acordar","caminhar","correr","escutar","falar","pensar","piscar","bocejar","feliz","curioso","preocupado","carinho","comemorar","alerta","gamer","developer")

@lru_cache(maxsize=96)
def frame(state,phase,size):
    svg=(ASSETS/"dk-ai.svg").read_text()
    w=math.sin(phase*math.pi/4)
    bob=abs(w)*(7 if state in ("comemorar","correr") else 3 if state=="caminhar" else 1)
    rot=(5*w if state in ("carinho","feliz","curioso","acordar") else 0)
    svg=svg.replace('<g id="body"',f'<g id="body" transform="translate(0 {-bob:.2f}) rotate({rot:.2f} 95 130)"')
    svg=svg.replace('<path id="tail"',f'<path id="tail" transform="rotate({5*w:.2f} 128 130)"')
    if state in ("dormir","piscar") or state=="sentar" and phase==7:
        start=svg.index('<g id="eyes"'); end=svg.index('<g fill="#dc9b87"')
        svg=svg[:start]+'<path d="M63 74 Q70 79 77 73 M105 73 Q112 79 119 72" fill="none"/>'+svg[end:]
    if state in ("bocejar","falar"):
        svg=svg.replace('<path id="mouth"',f'<ellipse cx="92" cy="87" rx="4" ry="{3+abs(w)*4:.1f}" fill="#b77874"/><path opacity="0" id="mouth"')
    marks={"dormir":"z","escutar":"♪","pensar":"…","curioso":"?","alerta":"!","preocupado":"!","carinho":"♥","feliz":"♥","comemorar":"✦","gamer":"🎧","developer":"{}","acordar":"☀"}
    if state in marks:
        svg=svg.replace("</svg>",f'<text x="151" y="{34+w*2:.1f}" fill="#537961" font-size="24" font-family="sans-serif">{marks[state]}</text></svg>')
    loader=GdkPixbuf.PixbufLoader.new_with_type("svg")
    loader.set_size(size,round(size*160/192))
    loader.write(svg.encode()); loader.close()
    return loader.get_pixbuf()

class Cat(Gtk.Image):
    def __init__(self,size=150):
        super().__init__()
        self.size,self.state,self.phase=size,"sentar",0
        self.tick(False)
    def tick(self,animate):
        self.phase=(self.phase+1)%8 if animate else 0
        self.set_from_pixbuf(frame(self.state,self.phase,self.size))
