# ==========================================
# SMART STOCK MANAGER — modo demonstração (MODO_DEMO=true)
# Para publicar uma versão aberta (ex.: Render) sem risco:
#   - as contas de demonstração não podem ter a senha ou o cadastro alterados;
#   - backups, usuários, LGPD e redefinição de senha ficam bloqueados;
#   - o banco volta ao estado original uma vez por dia (e na subida do servidor).
# ==========================================

import os
import threading
from datetime import date

from app.database import stock_db

CONTAS = [
    {"email": "admin@smartstock.com", "senha": "123456", "perfil": "Administrador"},
    {"email": "operador@smartstock.com", "senha": "123456", "perfil": "Operador"},
]

# (método, início do caminho) que não funcionam na demonstração
BLOQUEADOS = [
    ("POST", "/api/me/senha"),
    ("POST", "/api/senha/"),
    ("POST", "/api/usuarios"),
    ("PUT", "/api/usuarios/"),
    ("POST", "/api/admin/backups"),
]

_trava = threading.Lock()
_ultimo_reset = None


def ativo():
    return os.getenv("MODO_DEMO", "false").lower() in ("1", "true", "sim")


def bloqueado(metodo, caminho):
    return any(metodo == m and caminho.startswith(p) for m, p in BLOQUEADOS)


def resetar_se_preciso(destino, hoje=None):
    """Recria o banco a partir do SQL original quando o dia muda. Devolve True se recriou."""
    global _ultimo_reset
    hoje = hoje or date.today()
    if _ultimo_reset == hoje:
        return False
    with _trava:
        if _ultimo_reset == hoje:
            return False
        stock_db.criar_banco(destino, sobrescrever=True)
        _ultimo_reset = hoje
        return True


def info():
    return {"contas": CONTAS, "reset": "todo dia à meia-noite (horário do servidor)"}
