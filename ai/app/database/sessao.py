# Conexão com o banco por requisição (uma conexão SQLite por requisição Flask).

from flask import current_app, g

from app.database import stock_db


def banco():
    if "banco" not in g:
        g.banco = stock_db.conectar(current_app.config.get("DB_PATH", stock_db.ARQUIVO_DB))
    return g.banco


def fechar_banco(_erro=None):
    conexao = g.pop("banco", None)
    if conexao is not None:
        conexao.close()
