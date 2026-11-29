"""Pedidos administrativos limitados ao serviço logind e ao Polkit da sessão."""
from .system import run

def request(action):
    operations={"suspend":"suspend","reboot":"reboot","shutdown":"poweroff"}
    if action not in operations:raise ValueError("Operação de energia não permitida.")
    run(["loginctl",operations[action]],30)
    return "Pedido aceito pelo logind."
