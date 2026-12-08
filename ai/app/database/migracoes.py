# ==========================================
# SMART STOCK MANAGER — migrations do banco
# ==========================================
#
# Cada mudança de estrutura é uma migration numerada, aplicada uma única vez
# e registrada na tabela schema_migrations (mesma ideia do Flyway/Alembic).
# Para mudar o banco: acrescente uma migration no fim da lista — nunca edite uma já publicada.
#
# Bancos criados antes das migrations recebem um "baseline": as migrations cujas
# tabelas já existem são marcadas como aplicadas sem rodar de novo.

import re
from datetime import datetime
from pathlib import Path

from app.database.conexao import tabela_existe


ARQUIVO_CARGA = Path(__file__).resolve().parents[2] / "data" / "smart_stock_manager_1000.sql"


def _id_automatico(dialeto):
    return "SERIAL PRIMARY KEY" if dialeto == "postgres" else "INTEGER PRIMARY KEY AUTOINCREMENT"


def _texto_longo(dialeto):
    return "TEXT"


# ---------- 001: estrutura original + carga de 15 fornecedores, 150 produtos e 1.000 movimentações ----------

def _m001(conexao):
    script = ARQUIVO_CARGA.read_text(encoding="utf-8")
    if conexao.dialeto == "sqlite":
        # GREATEST não existe no SQLite; MAX com 2+ argumentos faz o mesmo.
        script = re.sub(r"\bGREATEST\s*\(", "MAX(", script, flags=re.IGNORECASE)
    else:
        # No PostgreSQL a view depende das tabelas: DROP ... CASCADE
        script = re.sub(r"DROP TABLE IF EXISTS (\w+);", r"DROP TABLE IF EXISTS \1 CASCADE;", script)
    return script


# ---------- 002: usuários e pedidos de compra ----------

def _m002(conexao):
    return f"""
    CREATE TABLE IF NOT EXISTS usuarios (
        id_usuario {_id_automatico(conexao.dialeto)},
        nome VARCHAR(100) NOT NULL,
        email VARCHAR(150) NOT NULL UNIQUE,
        senha_hash VARCHAR(255) NOT NULL,
        perfil VARCHAR(20) NOT NULL CHECK (perfil IN ('admin', 'operador')),
        ativo INTEGER NOT NULL DEFAULT 1,
        criado_em TIMESTAMP NOT NULL
    );

    CREATE TABLE IF NOT EXISTS pedidos_compra (
        id_pedido VARCHAR(15) PRIMARY KEY,
        id_fornecedor VARCHAR(15) NOT NULL REFERENCES fornecedores(id_fornecedor),
        status VARCHAR(20) NOT NULL CHECK (status IN ('Aberto', 'Enviado', 'Recebido', 'Cancelado')),
        criado_em TIMESTAMP NOT NULL,
        criado_por VARCHAR(100),
        enviado_em TIMESTAMP,
        recebido_em TIMESTAMP,
        recebido_por VARCHAR(100),
        observacao VARCHAR(300)
    );

    CREATE TABLE IF NOT EXISTS itens_pedido (
        id_pedido VARCHAR(15) NOT NULL REFERENCES pedidos_compra(id_pedido),
        sku VARCHAR(15) NOT NULL REFERENCES produtos(sku),
        quantidade INT NOT NULL CHECK (quantidade > 0),
        custo_unitario_brl DECIMAL(10, 2) NOT NULL,
        PRIMARY KEY (id_pedido, sku)
    );

    CREATE INDEX IF NOT EXISTS idx_pedidos_status ON pedidos_compra(status);
    """


# ---------- 003: auditoria, segurança do login e conversas da IA ----------

def _m003(conexao):
    d = conexao.dialeto
    return f"""
    CREATE TABLE IF NOT EXISTS auditoria (
        id_auditoria {_id_automatico(d)},
        data_hora TIMESTAMP NOT NULL,
        id_usuario INTEGER,
        usuario VARCHAR(100),
        acao VARCHAR(40) NOT NULL,
        entidade VARCHAR(40) NOT NULL,
        chave VARCHAR(60),
        antes {_texto_longo(d)},
        depois {_texto_longo(d)},
        ip VARCHAR(64),
        servico VARCHAR(20) NOT NULL DEFAULT 'python'
    );
    CREATE INDEX IF NOT EXISTS idx_auditoria_data ON auditoria(data_hora);
    CREATE INDEX IF NOT EXISTS idx_auditoria_entidade ON auditoria(entidade, chave);

    ALTER TABLE usuarios ADD COLUMN tentativas_falhas INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE usuarios ADD COLUMN bloqueado_ate TIMESTAMP;
    ALTER TABLE usuarios ADD COLUMN deve_trocar_senha INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE usuarios ADD COLUMN ultimo_login TIMESTAMP;
    ALTER TABLE usuarios ADD COLUMN versao_token INTEGER NOT NULL DEFAULT 1;

    CREATE TABLE IF NOT EXISTS conversas (
        id_conversa VARCHAR(36) PRIMARY KEY,
        id_usuario INTEGER NOT NULL REFERENCES usuarios(id_usuario),
        titulo VARCHAR(80) NOT NULL,
        contexto {_texto_longo(d)},
        criada_em TIMESTAMP NOT NULL,
        atualizada_em TIMESTAMP NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_conversas_usuario ON conversas(id_usuario, atualizada_em);

    CREATE TABLE IF NOT EXISTS mensagens_ia (
        id_mensagem {_id_automatico(d)},
        id_conversa VARCHAR(36) NOT NULL REFERENCES conversas(id_conversa) ON DELETE CASCADE,
        data_hora TIMESTAMP NOT NULL,
        mensagem {_texto_longo(d)} NOT NULL,
        resposta {_texto_longo(d)} NOT NULL,
        extras {_texto_longo(d)}
    );
    CREATE INDEX IF NOT EXISTS idx_mensagens_conversa ON mensagens_ia(id_conversa);
    """


# ---------- 004: fotos dos produtos ----------
# Guardadas no próprio banco (base64), para funcionar igual no SQLite, no PostgreSQL,
# no Docker e na demonstração online, sem depender de uma pasta de arquivos.

def _m004(conexao):
    d = conexao.dialeto
    return f"""
    CREATE TABLE IF NOT EXISTS produto_imagens (
        sku VARCHAR(15) PRIMARY KEY REFERENCES produtos(sku) ON DELETE CASCADE,
        tipo VARCHAR(30) NOT NULL,
        imagem {_texto_longo(d)} NOT NULL,
        miniatura {_texto_longo(d)} NOT NULL,
        largura INTEGER NOT NULL,
        altura INTEGER NOT NULL,
        versao INTEGER NOT NULL DEFAULT 1,
        atualizado_em TIMESTAMP NOT NULL,
        atualizado_por VARCHAR(100)
    );
    """


# versão, descrição, gerador do SQL, tabela que indica que a migration já existe (baseline)
MIGRACOES = [
    ("001", "estrutura e carga inicial", _m001, "produtos"),
    ("002", "usuarios e pedidos de compra", _m002, "pedidos_compra"),
    ("003", "auditoria, seguranca do login e conversas da IA", _m003, "auditoria"),
    ("004", "fotos dos produtos", _m004, "produto_imagens"),
]


def _agora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def aplicadas(conexao):
    if not tabela_existe(conexao, "schema_migrations"):
        return set()
    return {linha[0] for linha in conexao.execute("SELECT versao FROM schema_migrations")}


def migrar(conexao):
    """Aplica as migrations pendentes. Retorna as versões aplicadas agora."""
    postgres = conexao.dialeto == "postgres"

    if postgres:
        # Um processo por vez (vários containers podem subir juntos)
        conexao.execute("SELECT pg_advisory_lock(7400101)")

    try:
        conexao.executescript("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                versao VARCHAR(10) PRIMARY KEY,
                descricao VARCHAR(120) NOT NULL,
                aplicada_em TIMESTAMP NOT NULL
            );
        """)

        feitas = aplicadas(conexao)
        primeira_execucao = not feitas
        novas = []

        for versao, descricao, gerar, tabela in MIGRACOES:
            if versao in feitas:
                continue

            if primeira_execucao and tabela_existe(conexao, tabela):
                # Banco criado antes das migrations: esta estrutura já existe
                registro = f"{descricao} (baseline)"
            else:
                conexao.executescript(gerar(conexao))
                registro = descricao
                novas.append(versao)

            conexao.execute(
                "INSERT INTO schema_migrations (versao, descricao, aplicada_em) VALUES (?, ?, ?)",
                (versao, registro, _agora())
            )
            conexao.commit()

        return novas
    finally:
        if postgres:
            conexao.execute("SELECT pg_advisory_unlock(7400101)")
            conexao.commit()
