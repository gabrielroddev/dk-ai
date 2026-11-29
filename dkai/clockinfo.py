"""Respostas baseadas no relógio e no fuso da sessão Linux."""
from datetime import datetime

DAYS = ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
        "sexta-feira", "sábado", "domingo")

def clock_text(kind):
    current = datetime.now().astimezone()
    if kind == "date":
        return f"Hoje é {DAYS[current.weekday()]}, {current:%d/%m/%Y}."
    return f"Agora são {current:%H:%M} pelo relógio do computador."
