import argparse
import os
import sys
from pathlib import Path
from . import __version__,core
from .state import Store

def app_gui(background):
    import gi
    gi.require_version("Gtk","3.0")
    from gi.repository import Gtk,Gio
    if not Gtk.init_check()[0]:
        print("A sessão gráfica não está acessível. Use dk-ai --comando 'ram'.",file=sys.stderr)
        return 1
    from .desktop import Desktop
    app=Gtk.Application(application_id="br.dkai.Desktop",flags=Gio.ApplicationFlags.FLAGS_NONE)
    def activate(a):
        if hasattr(a,"ui"):a.ui.present()
        else:
            a.ui=Desktop(a,background)
            action=Gio.SimpleAction.new("parar",None)
            action.connect("activate",lambda *_:a.ui.stop())
            a.add_action(action)
            for name in ("panel","hide","cat_only","dock"):
                command=Gio.SimpleAction.new(name.replace("_","-"),None)
                command.connect("activate",lambda *_args,mode=name:a.ui.switch_view(mode))
                a.add_action(command)
    app.connect("activate",activate)
    return app.run([sys.argv[0]])

def desktop_action(action="parar"):
    from gi.repository import Gio,GLib
    try:
        bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
        owns=bus.call_sync("org.freedesktop.DBus","/org/freedesktop/DBus","org.freedesktop.DBus","NameHasOwner",
            GLib.Variant("(s)",("br.dkai.Desktop",)),None,0,1000,None).unpack()[0]
        if owns:
            bus.call_sync("br.dkai.Desktop","/br/dkai/Desktop","org.gtk.Actions","Activate",
                GLib.Variant("(sava{sv})",(action.replace("_","-"),[],{})),None,0,2000,None)
        return "Comando encaminhado à interface." if owns else "Nenhuma instância gráfica ativa nesta sessão."
    except GLib.Error:return "Barramento da sessão gráfica indisponível."

def main(argv=None):
    os.umask(0o077)
    parser=argparse.ArgumentParser(prog="dk-ai",description="Assistente pessoal local para Linux.")
    parser.add_argument("--version",action="version",version="DK AI "+__version__)
    grp=parser.add_mutually_exclusive_group()
    grp.add_argument("-c","--comando");grp.add_argument("--diagnostico",action="store_true")
    grp.add_argument("--transcrever",metavar="WAV");grp.add_argument("--falar",metavar="TEXTO")
    grp.add_argument("--background",action="store_true")
    parser.add_argument("--confirmar",action="store_true",help="autorizar a ação deste comando local")
    args=parser.parse_args(argv)
    if os.geteuid()==0:parser.exit(1,"Execute o DK com sua conta de usuário.\n")
    if not(args.comando or args.diagnostico or args.transcrever or args.falar):return app_gui(args.background)
    if args.transcrever or args.falar:
        from .voice_config import interpreter
        python=interpreter()
        if sys.executable!=python:
            os.execv(python,[python,str(Path(__file__).resolve().parents[1]/"main.py"),*(sys.argv[1:] if argv is None else argv)])
    s=Store()
    try:
        if args.transcrever:
            from .voice import transcribe
            print(transcribe(args.transcrever))
        elif args.falar:
            from .speech import play
            from .spoken import sentences
            from .voice_config import online_allowed
            play(sentences(args.falar,final=True)[0],s.pref("volume"),online_allowed(s))
        else:
            text=args.comando or "sistema"
            plan=core.plan(s,text)
            if plan.tool in ("stop","panel","dock","cat_only","hide"):
                print(desktop_action("parar" if plan.tool=="stop" else plan.tool))
            else:
                consent=core.confirmation(s,plan)
                if consent and plan.tool=="remote":
                    if not sys.stdin.isatty():raise core.Consent(consent+"\nConfirme em um terminal interativo ou na interface.")
                    approved=input(consent+"\nDigite SIM: ")=="SIM"
                else:approved=args.confirmar
                print(core.execute(s,text,approved))
        return 0
    except core.Consent as err:print(str(err),file=sys.stderr);return 3
    except KeyboardInterrupt:print("Interrompido.",file=sys.stderr);return 130
    except Exception as err:print(str(err)[:1600] or type(err).__name__,file=sys.stderr);return 1
    finally:s.close()

if __name__=="__main__":sys.exit(main())
