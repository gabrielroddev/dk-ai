"""Pesquisa explícita. Somente a consulta digitada ou reconhecida sai do computador."""
import re
from html.parser import HTMLParser
from . import __version__
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree

SITES = {
    "github": ("GitHub", "https://github.com/"),
    "git hub": ("GitHub", "https://github.com/"),
    "youtube": ("YouTube", "https://www.youtube.com/"),
    "python": ("Python", "https://www.python.org/"),
    "documentacao do python": ("Documentação do Python em português", "https://docs.python.org/pt-br/3/"),
    "documentacao python": ("Documentação do Python em português", "https://docs.python.org/pt-br/3/"),
    "linux mint": ("Linux Mint", "https://linuxmint.com/"),
    "download do linux mint": ("Baixar Linux Mint", "https://linuxmint.com/download.php"),
}
REQUEST = re.compile(
    r"^(?:(?:por favor|dk)[, ]+)*(?:(?:voce )?(?:pode|poderia|consegue) |(?:eu )?quero (?:que voce )?)?"
    r"(?:(?:me )?(?:da|de|dar|mand[ae]|mandar|pass[ae]|passar|envi[ae]|enviar|mostr[ae]|mostrar|conseguir|arrume|arruma|tem|quero)(?: pra mim| para mim)? |qual (?:e |eh )?|quais sao )?"
    r"(?:(?:(?:o|um|os|uns) )?(?:links?|sites?)(?: oficiais| oficial)?\b|"
    r"(?:pesquis(?:e|a|ar)|busc(?:ar|a)|busque|procur(?:e|a|ar))\b)"
    r"(?: (?:na (?:internet|web)|no google))?(?: (?:sobre|para|pra|do|da|dos|das|de|por))?\s*[: ,]?\s*"
)

def query(text, normalized):
    if "\n" in text or "`" in text:
        return None
    where = re.match(r"^onde (?:encontro|acho|posso encontrar|posso baixar) (?:a |o )?",normalized)
    if where:
        return text[where.end():].strip(" .,!?")
    match = REQUEST.match(normalized)
    if match:
        return text[match.end():].strip(" \t.,!?")
    return None

def safe_url(value):
    try:
        if not value or len(value) > 2048 or any(c.isspace() or ord(c)<32 for c in value):
            return False
        u = urlsplit(value)
        return u.scheme in ("http","https") and bool(u.hostname) and not (u.username or u.password)
    except ValueError:
        return False

def result_url(href):
    try:u = urlsplit(href)
    except ValueError:return ""
    if u.hostname in ("duckduckgo.com","lite.duckduckgo.com") and u.path.startswith("/l/"):
        href = parse_qs(u.query).get("uddg", [""])[0]
    return href if safe_url(href) else ""

class Results(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = []
        self.link = ""
        self.title = []
        self.snippet = None

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        classes = (attr.get("class") or "").split()
        if tag == "a" and "result-link" in classes:
            self.link = result_url(attr.get("href") or "")
            self.title = []
        if tag == "td" and "result-snippet" in classes and self.items:
            self.snippet = []

    def handle_data(self, data):
        if self.link:
            self.title.append(data)
        elif self.snippet is not None:
            self.snippet.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.link:
            self.items.append(["".join(self.title), self.link, ""])
            self.link = ""
        if tag == "td" and self.snippet is not None:
            self.items[-1][2] = "".join(self.snippet)
            self.snippet = None

def fetch(url):
    req = Request(url, headers={"User-Agent":f"Mozilla/5.0 (compatible; DK-AI/{__version__})", "Accept-Language":"pt-BR,pt;q=0.9"})
    with urlopen(req, timeout=4) as resp:
        data = resp.read(512001)
    if len(data)>512000:
        raise ValueError("Resposta de pesquisa muito grande.")
    return data

def known_site(term):
    from .core import norm
    key=re.sub(r"^(?:a|o) |[, ]+por favor$","",norm(term).strip(" .?!"))
    return SITES.get(key)

def lookup(term, online):
    if not term or len(term)>350:
        raise ValueError("O que você quer pesquisar? Use até 350 caracteres.")
    known = known_site(term)
    if known:
        return "\n".join(known)
    params = urlencode({"q":term})
    manual = "https://duckduckgo.com/?" + params
    if not online:
        return "A pesquisa online está pausada. Você pode abrir a busca no navegador.\n"+manual
    items = []
    try:
        parser = Results()
        parser.feed(fetch("https://lite.duckduckgo.com/lite/?"+params+"&kl=br-pt").decode("utf-8",errors="replace"))
        items = parser.items
    except (OSError, ValueError):
        pass
    if not items:
        try:
            rss = ElementTree.fromstring(fetch("https://www.bing.com/search?format=rss&setlang=pt-br&"+params))
            items = [(i.findtext("title"),i.findtext("link"),i.findtext("description")) for i in rss.findall("./channel/item")]
        except (OSError, ValueError, ElementTree.ParseError):
            pass
    blocks = []
    seen = set()
    for title, url, summary in items:
        if not title or not safe_url(url) or url in seen:
            continue
        seen.add(url)
        title = " ".join(title.split())[:160]
        snippet = " ".join((summary or "").split())[:260]
        blocks.append("\n".join(filter(None,(title,snippet,url))))
        if len(blocks)==3:
            break
    return "\n\n".join(blocks) if blocks else "Não consegui obter resultados agora. Abrir a busca no navegador\n"+manual
