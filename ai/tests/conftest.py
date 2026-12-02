# Configuração comum dos testes.
#
# Por padrão os testes usam SQLite. Para rodar a mesma suíte no PostgreSQL:
#   PG_TESTE_URL=postgresql://postgres@127.0.0.1:5432/postgres python -m pytest
# Cada teste recebe um banco limpo (o schema public é recriado).

import os

import pytest

from app.database import conexao as conexao_db
from app.database import stock_db

PG_TESTE_URL = os.getenv("PG_TESTE_URL")


if PG_TESTE_URL:

    try:
        import psycopg  # noqa: F401
    except ImportError:
        from tests import pgmini
        conexao_db.DRIVER = pgmini

    _conectar = stock_db.conectar

    def _limpar():
        bruta = conexao_db.abrir(PG_TESTE_URL)
        bruta.executescript("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        bruta.close()
        stock_db._preparados.discard(PG_TESTE_URL)

    @pytest.fixture(autouse=True)
    def banco_postgres(monkeypatch):
        # Schema vazio; as migrations rodam na primeira conexão do teste (depois das variáveis de ambiente dele)
        _limpar()

        def criar(destino=None, origem=None, sobrescrever=False):
            if sobrescrever:
                _limpar()
            _conectar(PG_TESTE_URL).close()
            return PG_TESTE_URL

        monkeypatch.setattr(stock_db, "criar_banco", criar)
        monkeypatch.setattr(stock_db, "conectar", lambda destino=None: _conectar(PG_TESTE_URL))
