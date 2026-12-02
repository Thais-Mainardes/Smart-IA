# ==========================================
# SMART STOCK MANAGER — conexão com o banco
# ==========================================
#
# O mesmo código roda em dois bancos:
#   SQLite      padrão (arquivo ai/data/smart_stock.db), ideal para usar no próprio computador
#   PostgreSQL  produção: defina DATABASE_URL=postgresql://usuario:senha@servidor:5432/banco
#
# Para o PostgreSQL, a conexão imita a interface do sqlite3 que o sistema usa
# (execute com "?", linhas acessíveis por nome e posição, "with conexao:" como transação),
# então as regras de negócio não precisam saber qual banco está por trás.

import re
import sqlite3
from datetime import date, datetime
from decimal import Decimal


# Driver do PostgreSQL (psycopg 3). Os testes podem trocar por outro com a mesma interface.
DRIVER = None


def eh_postgres(destino):
    return str(destino).startswith(("postgresql://", "postgres://"))


def descrever(destino):
    """Texto para mostrar no terminal, sem a senha."""
    if eh_postgres(destino):
        return re.sub(r"://([^:/@]+):[^@]+@", r"://\1:***@", str(destino))
    return str(destino)


# ---------- SQLite ----------

class ConexaoSqlite(sqlite3.Connection):
    dialeto = "sqlite"


def abrir_sqlite(caminho):
    conexao = sqlite3.connect(caminho, check_same_thread=False, timeout=10, factory=ConexaoSqlite)
    conexao.row_factory = sqlite3.Row
    conexao.execute("PRAGMA foreign_keys = ON")
    # WAL: os serviços Python, Java e C# podem usar o mesmo arquivo ao mesmo tempo
    conexao.execute("PRAGMA journal_mode = WAL")
    conexao.execute("PRAGMA busy_timeout = 10000")
    return conexao


# ---------- PostgreSQL ----------

class Linha:
    """Linha de resultado com o mesmo comportamento de sqlite3.Row: linha["coluna"], linha[0] e dict(linha)."""

    __slots__ = ("_colunas", "_valores", "_indice")

    def __init__(self, colunas, valores):
        self._colunas = colunas
        self._valores = valores
        self._indice = {nome: i for i, nome in enumerate(colunas)}

    def __getitem__(self, chave):
        if isinstance(chave, (int, slice)):
            return self._valores[chave]
        return self._valores[self._indice[chave]]

    def keys(self):
        return list(self._colunas)

    def __iter__(self):
        return iter(self._valores)

    def __len__(self):
        return len(self._valores)

    def __repr__(self):
        return f"Linha({dict(zip(self._colunas, self._valores))})"


def _valor(valor):
    """Tipos do PostgreSQL → os mesmos que o SQLite devolve (datas como texto, NUMERIC como float)."""
    if isinstance(valor, Decimal):
        return int(valor) if valor == valor.to_integral_value() and valor.as_tuple().exponent >= 0 else float(valor)
    if isinstance(valor, datetime):
        return valor.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(valor, date):
        return valor.isoformat()
    return valor


def traduzir(sql, com_parametros):
    """Placeholders "?" do SQLite → "%s" do psycopg (fora de textos entre aspas)."""
    if not com_parametros:
        return sql
    partes = re.split(r"('(?:[^']|'')*')", sql)
    for i in range(0, len(partes), 2):
        partes[i] = partes[i].replace("%", "%%").replace("?", "%s")
    return "".join(partes)


class CursorPostgres:

    def __init__(self, cursor):
        self._cursor = cursor
        self._colunas = [d[0] for d in cursor.description] if cursor.description else []

    @property
    def rowcount(self):
        return self._cursor.rowcount

    def _linha(self, valores):
        return Linha(self._colunas, tuple(_valor(v) for v in valores))

    def fetchone(self):
        valores = self._cursor.fetchone() if self._colunas else None
        return self._linha(valores) if valores is not None else None

    def fetchall(self):
        return [self._linha(v) for v in self._cursor.fetchall()] if self._colunas else []

    def __iter__(self):
        return iter(self.fetchall())


class ConexaoPostgres:
    dialeto = "postgres"

    def __init__(self, url):
        driver = DRIVER
        if driver is None:
            try:
                import psycopg as driver  # noqa: N813
            except ImportError as erro:
                raise RuntimeError(
                    "Para usar PostgreSQL instale o driver: pip install \"psycopg[binary]\""
                ) from erro
        self._conexao = driver.connect(url)

    def execute(self, sql, parametros=()):
        parametros = tuple(parametros or ())
        cursor = self._conexao.cursor()
        cursor.execute(traduzir(sql, bool(parametros)), parametros or None)
        return CursorPostgres(cursor)

    def executemany(self, sql, lista):
        for parametros in lista:
            self.execute(sql, parametros)

    def executescript(self, script):
        self._conexao.cursor().execute(script)
        self._conexao.commit()

    def commit(self):
        self._conexao.commit()

    def rollback(self):
        self._conexao.rollback()

    def close(self):
        self._conexao.close()

    # "with conexao:" — confirma no fim ou desfaz se der erro (igual ao sqlite3)
    def __enter__(self):
        return self

    def __exit__(self, tipo, erro, rastro):
        if tipo is None:
            self.commit()
        else:
            self.rollback()
        return False


def abrir(destino):
    return ConexaoPostgres(str(destino)) if eh_postgres(destino) else abrir_sqlite(destino)


def tabela_existe(conexao, nome):
    if conexao.dialeto == "postgres":
        sql = "SELECT 1 FROM information_schema.tables WHERE table_schema = current_schema() AND table_name = ?"
    else:
        sql = "SELECT 1 FROM sqlite_master WHERE type IN ('table', 'view') AND name = ?"
    return conexao.execute(sql, (nome,)).fetchone() is not None
