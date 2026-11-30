import re
import unicodedata
from datetime import date
from decimal import Decimal

MONTHS = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()
LETTERS = dict(
    zip(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        "á bê cê dê ê efe gê agá i jota cá ele eme ene ó pê quê erre esse tê u vê dáblio xis ípsilon zê".split(),
    )
)
NUMBER = r"[-+]?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?"
IGNORED = re.compile(
    r"```[\s\S]*?(?:```|$)|`[^`\n]*(?:`|$)|!?\[([^\]]*)\]\(https?://[^)]+\)|(?:https?://|www\.)[^\s<>]+|\([^()]*\)",
    re.I,
)
ABBREVIATION = re.compile(r"(?:\b(?:sr|sra|dr|dra|prof|art|pág|ex)|\b[A-Z])\.$", re.I)

REACTIONS = ("Certo, então", "Hmm, olha", "Entendi, é assim")
REACTION = re.compile(
    r"^\s*(" + "|".join(map(re.escape, REACTIONS)) + r")(?:\.{3}|…|[,!?]|\.(?!\.))(?=\s|$)", re.I
)


def sentences(text, final=False):
    protected = [m.span() for m in IGNORED.finditer(text)]
    chunks = []
    reaction = REACTION.match(text)
    start = reaction.end() if reaction else 0
    if reaction:
        chunks.append(reaction[0].strip())
    for m in re.finditer(r"[.!?…]+(?=\s|$)|\n\s*\n", text):
        if m.start() < start or any(a <= m.start() < b for a, b in protected):
            continue
        if m.group() == "." and (
            ABBREVIATION.search(text[start : m.end()])
            or (m.end() == len(text) and text[m.start() - 1 : m.start()].isdigit() and not final)
        ):
            continue
        part = text[start : m.end()].strip()
        if part:
            chunks.append(part)
        start = m.end()
    rest = text[start:]
    if final and rest.strip():
        chunks.append(rest.strip())
        rest = ""
    return chunks, rest


def words(value):
    from num2words import num2words

    return num2words(value, lang="pt_BR")


def number(value):
    return Decimal(value.replace(".", "").replace(",", "."))


def amount(m):
    value = number(m[1])
    scale = (m[2] or "").lower()
    value *= 1000 if scale == "mil" else 1000000 if scale else 1
    cents = round((abs(value) % 1) * 100)
    whole = int(abs(value))
    parts = []
    if whole or not cents:
        unit = "real" if whole == 1 else "reais"
        parts.append(words(whole) + (" de " if whole and whole % 1000000 == 0 else " ") + unit)
    if cents:
        parts.append(words(cents) + (" centavo" if cents == 1 else " centavos"))
    return ("menos " if value < 0 else "") + " e ".join(parts)


def day_words(year, month, day, original):
    try:
        d = date(int(year), int(month), int(day))
    except ValueError:
        return original
    return (
        ("primeiro" if d.day == 1 else words(d.day))
        + " de "
        + MONTHS[d.month - 1]
        + " de "
        + words(d.year)
    )


def time_words(m):
    h, minute = map(int, m.group().split(":"))
    if h > 23 or minute > 59:
        return m.group()
    name = (
        {0: "meia-noite", 12: "meio-dia"}.get(h)
        or {1: "uma", 2: "duas"}.get(h % 12)
        or words(h % 12)
    )
    if minute:
        name += " e " + ("meia" if minute == 30 else words(minute))
    if h not in (0, 12):
        name += " da " + ("manhã" if h < 12 else "tarde" if h < 18 else "noite")
    return name


def normalize(text):
    text = re.sub(
        r"(?m)^\s*(?:def |class |import |from \w+ import |const |let |return |print\(|console\.log\().*$",
        " ",
        text,
    )
    text = IGNORED.sub(lambda m: m[1] or " ", text)
    text = re.sub(r"(?m)^\s*(?:#{1,6}|[-*•>]|\d+[.)])\s+", "", text)
    while re.search(r"\([^()]*\)", text):
        text = re.sub(r"\([^()]*\)", " ", text)
    text = re.sub(r"[\*_~\[\]]", "", text)
    text = re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", lambda m: day_words(*m.groups(), m[0]), text)
    text = re.sub(
        r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", lambda m: day_words(m[3], m[2], m[1], m[0]), text
    )
    text = re.sub(r"\b\d{1,2}:\d{2}\b", time_words, text)
    text = re.sub(
        r"R\$\s*(" + NUMBER + r")(?:\s+(milhões|milhão|mil)\b)?", amount, text, flags=re.I
    )
    text = re.sub(r"(" + NUMBER + r")\s*%", lambda m: words(number(m[1])) + " por cento", text)
    text = re.sub(NUMBER, lambda m: words(number(m[0])), text)

    def acronym(m):
        if m[0] in ("NASA", "ONU", "SUS"):
            return m[0].capitalize()
        return "-".join(LETTERS[c] for c in m[0])

    text = re.sub(r"\b[A-Z]{2,8}\b", acronym, text)
    text = "".join(
        c
        for c in text
        if unicodedata.category(c) not in ("So", "Sk", "Cf") and c not in "\ufe0f\u20e3"
    )
    text = re.sub(r"(?<![.!?…,])\s*\n+\s*", ", ", text)
    text = re.sub(r" +([.,!?])", r"\1", " ".join(text.split())).strip(" ,")
    return text if any(c.isalnum() for c in text) else ""
