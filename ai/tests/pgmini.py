# ==========================================
# Driver mínimo do PostgreSQL só para os testes
# ==========================================
#
# Implementa o pedaço da interface do psycopg 3 que o sistema usa (connect, cursor,
# execute com %s, fetchone/fetchall, commit/rollback), falando o protocolo do
# PostgreSQL direto pelo socket. Serve para rodar a suíte de testes no PostgreSQL
# em máquinas sem o psycopg instalado. Em produção o sistema usa o psycopg.
#
# Uso: PG_TESTE_URL=postgresql://postgres@127.0.0.1:5432/postgres python -m pytest

import re
import socket
import struct
from datetime import date, datetime
from decimal import Decimal
from urllib.parse import urlparse


class Error(Exception):
    pass


def _literal(valor):
    if valor is None:
        return "NULL"
    if isinstance(valor, bool):
        return "TRUE" if valor else "FALSE"
    if isinstance(valor, (int, float, Decimal)):
        return repr(valor) if not isinstance(valor, Decimal) else str(valor)
    if isinstance(valor, (datetime, date)):
        return f"'{valor.isoformat(sep=' ') if isinstance(valor, datetime) else valor.isoformat()}'"
    return "'" + str(valor).replace("'", "''") + "'"


def _interpolar(sql, parametros):
    if parametros is None:
        return sql
    valores = iter(parametros)
    partes = re.split(r"('(?:[^']|'')*')", sql)
    for i in range(0, len(partes), 2):
        partes[i] = re.sub(r"%%|%s", lambda m: "%" if m.group(0) == "%%" else _literal(next(valores)), partes[i])
    return "".join(partes)


def _converter(oid, bruto):
    if bruto is None:
        return None
    texto = bruto.decode("utf-8")
    if oid in (20, 21, 23, 26):
        return int(texto)
    if oid in (700, 701):
        return float(texto)
    if oid == 1700:
        return Decimal(texto)
    if oid == 16:
        return texto == "t"
    if oid == 1114:
        return datetime.fromisoformat(texto)
    if oid == 1082:
        return date.fromisoformat(texto)
    return texto


class Cursor:

    def __init__(self, conexao):
        self._conexao = conexao
        self.description = None
        self.rowcount = -1
        self._linhas = []

    def execute(self, sql, parametros=None):
        if self._conexao.status == b"I":
            self._conexao._consulta("BEGIN")
        self.description, self._linhas, self.rowcount = self._conexao._consulta(_interpolar(sql, parametros))

    def fetchone(self):
        return self._linhas.pop(0) if self._linhas else None

    def fetchall(self):
        linhas, self._linhas = self._linhas, []
        return linhas


class Conexao:

    def __init__(self, url):
        dados = urlparse(url)
        self._sock = socket.create_connection((dados.hostname or "127.0.0.1", dados.port or 5432))
        self.status = b"I"
        corpo = struct.pack("!i", 196608)
        for chave, valor in (("user", dados.username or "postgres"), ("database", (dados.path or "/postgres")[1:] or "postgres")):
            corpo += chave.encode() + b"\0" + valor.encode() + b"\0"
        corpo += b"\0"
        self._sock.sendall(struct.pack("!i", len(corpo) + 4) + corpo)
        self._ler_ate_pronto()

    def _receber(self, n):
        dados = b""
        while len(dados) < n:
            parte = self._sock.recv(n - len(dados))
            if not parte:
                raise Error("conexão fechada pelo servidor")
            dados += parte
        return dados

    def _mensagem(self):
        tipo = self._receber(1)
        tamanho = struct.unpack("!i", self._receber(4))[0]
        return tipo, self._receber(tamanho - 4)

    def _ler_ate_pronto(self):
        descricao, linhas, contagem, erro = None, [], -1, None
        tipos = []
        while True:
            tipo, corpo = self._mensagem()
            if tipo == b"R":
                if struct.unpack("!i", corpo[:4])[0] != 0:
                    raise Error("só autenticação 'trust' é suportada")
            elif tipo == b"T":
                n = struct.unpack("!h", corpo[:2])[0]
                pos, descricao, tipos = 2, [], []
                for _ in range(n):
                    fim = corpo.index(b"\0", pos)
                    nome = corpo[pos:fim].decode()
                    oid = struct.unpack("!i", corpo[fim + 7:fim + 11])[0]
                    descricao.append((nome, oid))
                    tipos.append(oid)
                    pos = fim + 19
                linhas = []
            elif tipo == b"D":
                n = struct.unpack("!h", corpo[:2])[0]
                pos, valores = 2, []
                for i in range(n):
                    tamanho = struct.unpack("!i", corpo[pos:pos + 4])[0]
                    pos += 4
                    bruto = None if tamanho < 0 else corpo[pos:pos + tamanho]
                    pos += max(tamanho, 0)
                    valores.append(_converter(tipos[i], bruto))
                linhas.append(tuple(valores))
            elif tipo == b"C":
                etiqueta = corpo[:-1].decode()
                ultimo = etiqueta.split()[-1]
                contagem = int(ultimo) if ultimo.isdigit() else -1
            elif tipo == b"E":
                campos = dict((c[:1], c[1:]) for c in corpo.split(b"\0") if c)
                erro = Error(campos.get(b"M", b"erro").decode() + " | " + campos.get(b"C", b"").decode())
            elif tipo == b"Z":
                self.status = corpo[:1]
                if erro:
                    raise erro
                return descricao, linhas, contagem

    def _consulta(self, sql):
        corpo = sql.encode("utf-8") + b"\0"
        self._sock.sendall(b"Q" + struct.pack("!i", len(corpo) + 4) + corpo)
        return self._ler_ate_pronto()

    def cursor(self):
        return Cursor(self)

    def commit(self):
        if self.status != b"I":
            self._consulta("COMMIT")

    def rollback(self):
        if self.status != b"I":
            self._consulta("ROLLBACK")

    def close(self):
        try:
            self.rollback()
            self._sock.sendall(b"X" + struct.pack("!i", 4))
        finally:
            self._sock.close()


def connect(url):
    return Conexao(url)
