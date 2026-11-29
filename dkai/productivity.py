import ast
import math
import operator
import re
from datetime import datetime,timedelta

def calc(expr):
    expr=expr.replace(",",".")
    if len(expr)>120 or not re.fullmatch(r"[\d\s.+*/%()-]+",expr): raise ValueError("Expressão numérica inválida.")
    ops={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,
         ast.FloorDiv:operator.floordiv,ast.Mod:operator.mod,ast.UAdd:operator.pos,ast.USub:operator.neg}
    def val(n):
        if isinstance(n,ast.Constant) and type(n.value) in (int,float): result=n.value
        elif isinstance(n,ast.UnaryOp) and type(n.op) in ops: result=ops[type(n.op)](val(n.operand))
        elif isinstance(n,ast.BinOp) and type(n.op) in ops: result=ops[type(n.op)](val(n.left),val(n.right))
        else: raise ValueError("Operação fora dos limites da calculadora.")
        if not math.isfinite(result) or abs(result)>1e20: raise ValueError("Número fora do limite.")
        return result
    return str(val(ast.parse(expr,mode="eval").body))

def remind(body,clock=None):
    clock=clock or datetime.now()
    body=body.rstrip(".!? ")
    m=re.search(r"\s+(amanhã|amanha|hoje)(?:\s+[àa]s?\s+(\d{1,2})(?:[:h](\d{2}))?)?$",body,re.I)
    if m:
        date=(clock+timedelta(days=int(m[1].lower()!="hoje"))).date()
        due=datetime.combine(date,datetime.min.time()).replace(hour=int(m[2] or 9),minute=int(m[3] or 0))
        label=body[:m.start()].strip()
    else:
        m=re.search(r"\s+em\s+(\d{1,5})\s+(segundos?|minutos?|horas?|dias?)$",body,re.I)
        if not m: raise ValueError("Use «lembre-me de revisar amanhã às 9h30» ou «lembre-me de sair em 5 minutos».")
        unit={"s":"seconds","m":"minutes","h":"hours","d":"days"}[m[2][0].lower()]
        due=clock+timedelta(**{unit:int(m[1])})
        label=body[:m.start()].strip()
    if due<=clock: raise ValueError("Escolha um horário futuro.")
    return label,due.isoformat(timespec="seconds")

def listing(rows):
    return "\n".join(f"{'✓' if r['done'] else '•'} #{r['id']}  {r['body']}"+(f"  ·  {r['due'].replace('T',' ')}" if r['due'] else "") for r in rows) or "Nenhum item salvo."

def due_items(store):
    return list(store.db.execute("select * from items where kind='tarefa' and done=0 and notified=0 and due<=? order by due limit 12",(datetime.now().isoformat(timespec="seconds"),)))

def acknowledge(store,item):
    with store.db: store.db.execute("update items set notified=1 where id=?",(item,))
