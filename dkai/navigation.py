"""Navegação do painel e conversas locais."""
import ctypes
import gi
gi.require_version("PangoCairo","1.0")
from dataclasses import dataclass, field
from gi.repository import Gtk, Pango, PangoCairo
from .mascot import ASSETS

def app_fonts():
    fc=ctypes.CDLL("libfontconfig.so.1")
    fc.FcConfigGetCurrent.restype=ctypes.c_void_p
    fc.FcConfigAppFontAddFile.argtypes=(ctypes.c_void_p,ctypes.c_char_p)
    config=fc.FcConfigGetCurrent()
    for path in (ASSETS/"fonts").glob("*.ttf"):
        fc.FcConfigAppFontAddFile(config,bytes(path))
    PangoCairo.FontMap.get_default().changed()

@dataclass(eq=False)
class Conversation:
    id: int | None = None
    title: str = ""
    messages: list = field(default_factory=list)
    context: list = field(default_factory=list)
    loaded: bool = True
    coding: bool = False
    draft: str = ""

def action(icon,title,callback,style="tool",caption=False):
    from .desktop import box,css,label,pack
    b=css(Gtk.Button(),style)
    line=box(False,8);line.set_halign(Gtk.Align.CENTER)
    pack(line,Gtk.Image.new_from_icon_name(icon,Gtk.IconSize.BUTTON))
    if caption:pack(line,label(title))
    b.add(line);b.set_tooltip_text(title);b.get_accessible().set_name(title)
    b.connect("clicked",lambda *_:callback())
    return b

class Sidebar:
    def __init__(self,ui,shell):
        from .desktop import box,css,label,pack,scroll
        self.ui=ui
        rail=css(box(gap=6),"rail");pack(shell,rail)
        self.toggle=action("sidebar-show-symbolic","Recolher histórico",self.toggle_history,"rail-button")
        pack(rail,self.toggle)
        self.buttons={}
        for name,symbol,title,fn in [
                ("Início","document-edit-symbolic","Nova conversa",ui.new_chat),
                ("Conversas","document-open-recent-symbolic","Histórico",self.open_history),
                ("Segurança","security-high-symbolic","Ciber",lambda:ui.show("Segurança")),
                ("Gamer","input-gaming-symbolic","Gamer",lambda:ui.show("Gamer"))]:
            self.buttons[name]=pack(rail,action(symbol,title,fn,"rail-button"))
        gear=action("preferences-system-symbolic","Configurações",lambda:ui.show("Configurações"),"rail-button")
        rail.pack_end(gear,False,False,0);self.buttons["Configurações"]=gear

        self.drawer=css(box(gap=12),"sidebar");self.drawer.set_size_request(192,-1);pack(shell,self.drawer)
        pack(self.drawer,label("Conversas","sidebar-title"))
        pack(self.drawer,action("list-add-symbolic","Nova conversa",ui.new_chat,"new-chat",True))
        pack(self.drawer,label("Histórico","section-title"))
        self.rows=box(gap=3);pack(self.drawer,scroll(self.rows),True)
        self.drawer.set_no_show_all(True)
        for child in self.drawer.get_children():child.show_all()
        self.set_open(not ui.s.pref("sidebar_closed"))

    def set_open(self,visible):
        self.drawer.set_visible(visible)
        title="Recolher histórico" if visible else "Expandir histórico"
        self.toggle.set_tooltip_text(title);self.toggle.get_accessible().set_name(title)
        glyph=self.toggle.get_child().get_children()[0]
        glyph.set_from_icon_name("sidebar-hide-symbolic" if visible else "sidebar-show-symbolic",Gtk.IconSize.BUTTON)

    def toggle_history(self):
        visible=not self.drawer.get_visible()
        self.set_open(visible);self.ui.s.set("sidebar_closed",not visible)

    def open_history(self):
        self.set_open(True);self.ui.s.set("sidebar_closed",False)
        self.ui.show("Conversas" if self.ui.chat else "Início")

    def refresh(self):
        from .desktop import css,label,pack
        ui=self.ui
        for w in self.rows.get_children():w.destroy()
        if not ui.threads:pack(self.rows,label("Nenhuma conversa ainda.","muted"))
        for thread in ui.threads:
            row=css(Gtk.Button(),"history-row")
            title=Gtk.Label(label=thread.title,xalign=0)
            title.set_ellipsize(Pango.EllipsizeMode.END);title.set_max_width_chars(19)
            row.add(title);row.set_tooltip_text(thread.title)
            if ui.page=="Conversas" and thread is ui.conversation:css(row,"selected")
            row.connect("clicked",lambda _,t=thread:ui.select_chat(t))
            pack(self.rows,row)
        for name,btn in self.buttons.items():
            active=ui.page if ui.page in self.buttons else "Configurações"
            ctx=btn.get_style_context()
            (ctx.add_class if name==active else ctx.remove_class)("selected")
        self.rows.show_all()
