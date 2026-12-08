# ==========================================
# SMART STOCK MANAGER
# Banco de dados (SQLite) — produtos, fornecedores e movimentações
# ==========================================
#
# Na primeira execução, o banco ai/data/smart_stock.db é criado a partir
# do script ai/data/smart_stock_manager_1000.sql. Para recriar do zero,
# apague o arquivo .db (ou rode: python server.py --reset-db).

import re
import threading
from datetime import datetime
from pathlib import Path

from app.database import auditoria
from app.database import conexao as conexao_db


PASTA_DADOS = Path(__file__).resolve().parents[2] / "data"
ARQUIVO_SQL = PASTA_DADOS / "smart_stock_manager_1000.sql"
ARQUIVO_DB = PASTA_DADOS / "smart_stock.db"

_trava = threading.RLock()


class ErroDeNegocio(ValueError):
    """Erro de validação que vira resposta 400/404/409 na API."""

    def __init__(self, mensagem, status=400):
        super().__init__(mensagem)
        self.status = status


# ==========================================
# REGRAS DO NEGÓCIO
# ==========================================

UNIDADES = ["UN", "CX", "PCT", "FD", "RL", "JG", "PAR", "GL", "KG", "L", "M"]

# tipo → sinal da quantidade e qual preço registrar
TIPOS_MOVIMENTACAO = {
    "Entrada (Compra)": {"sinal": 1, "preco": "custo"},
    "Devolução Cliente": {"sinal": 1, "preco": "venda"},
    "Saída (Venda)": {"sinal": -1, "preco": "venda"},
    "Saída (Uso Interno)": {"sinal": -1, "preco": "custo"},
    "Ajuste (Inventário)": {"sinal": 0, "preco": "custo"},  # sinal vem da quantidade
}

LIMITE_CRITICO = 0.35  # mesma regra das views do script SQL


def status_estoque(atual, minimo):
    """Mesma regra de vw_dashboard_kpis: verde, âmbar e vermelho."""
    if atual <= 0:
        return "Vermelho (Sem Estoque)"
    if atual <= minimo * LIMITE_CRITICO:
        return "Vermelho (Crítico)"
    if atual <= minimo:
        return "Âmbar (Estoque Baixo)"
    return "Verde (Normal)"


def chave_status(atual, minimo):
    if atual <= minimo * LIMITE_CRITICO:
        return "low"
    if atual <= minimo:
        return "warning"
    return "normal"


# ==========================================
# CONEXÃO E CRIAÇÃO
# ==========================================

_preparados = set()
_trava_migracao = threading.Lock()


def criar_banco(destino=None, origem=None, sobrescrever=False):
    """Cria (ou recria) o banco aplicando as migrations. Aceita caminho do SQLite ou URL do PostgreSQL."""
    destino = destino or ARQUIVO_DB

    if conexao_db.eh_postgres(destino):
        if sobrescrever:
            bruta = conexao_db.abrir(destino)
            bruta.executescript("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
            bruta.close()
            _preparados.discard(str(destino))
        conectar(destino).close()
        return destino

    destino = Path(destino)
    if destino.exists() and sobrescrever:
        for extra in (destino, destino.with_name(destino.name + "-wal"), destino.with_name(destino.name + "-shm")):
            if extra.exists():
                extra.unlink()
        _preparados.discard(str(destino))

    destino.parent.mkdir(parents=True, exist_ok=True)
    conectar(destino).close()
    return destino


def conectar(destino=None):
    """Abre uma conexão; na primeira vez em cada banco, aplica as migrations pendentes."""
    destino = destino or ARQUIVO_DB
    if not conexao_db.eh_postgres(destino):
        Path(destino).parent.mkdir(parents=True, exist_ok=True)

    conexao = conexao_db.abrir(destino)

    chave = str(destino)
    if chave not in _preparados:
        with _trava_migracao:
            if chave not in _preparados:
                from app.database import migracoes
                from app.database.extras import criar_usuarios_iniciais
                migracoes.migrar(conexao)
                criar_usuarios_iniciais(conexao)
                _preparados.add(chave)

    return conexao


def _linhas(cursor):
    return [dict(linha) for linha in cursor.fetchall()]


def _proximo_id(conexao, tabela, coluna, prefixo, digitos):
    ultimo = conexao.execute(
        f"SELECT {coluna} FROM {tabela} WHERE {coluna} LIKE ? ORDER BY {coluna} DESC LIMIT 1",
        (f"{prefixo}%",)
    ).fetchone()

    numero = int(ultimo[0][len(prefixo):]) + 1 if ultimo else 1
    return f"{prefixo}{numero:0{digitos}d}"


# ==========================================
# CONSULTAS
# ==========================================

SQL_PRODUTOS = """
    SELECT p.*, f.razao_social AS fornecedor, f.lead_time_dias
    FROM produtos p
    JOIN fornecedores f ON f.id_fornecedor = p.id_fornecedor_padrao
"""


def _enriquecer_produto(produto):
    atual = produto["estoque_atual"]
    produto["status"] = chave_status(atual, produto["estoque_minimo"])
    produto["sugestao_compra"] = max(produto["estoque_maximo"] - atual, 0) if produto["status"] != "normal" else 0
    produto["valor_estoque_brl"] = round(atual * produto["custo_unitario_brl"], 2)
    return produto


def listar_produtos(conexao):
    return [_enriquecer_produto(p) for p in _linhas(conexao.execute(SQL_PRODUTOS + " ORDER BY p.sku"))]


def buscar_produto(conexao, sku):
    linha = conexao.execute(SQL_PRODUTOS + " WHERE p.sku = ?", (sku,)).fetchone()

    if linha is None:
        raise ErroDeNegocio("Produto não encontrado.", 404)

    return _enriquecer_produto(dict(linha))


def listar_fornecedores(conexao):
    return _linhas(conexao.execute("""
        SELECT f.*, COUNT(p.sku) AS total_produtos
        FROM fornecedores f
        LEFT JOIN produtos p ON p.id_fornecedor_padrao = f.id_fornecedor
        GROUP BY f.id_fornecedor
        ORDER BY f.id_fornecedor
    """))


def listar_movimentacoes(conexao, sku=None, limite=None):
    sql = """
        SELECT m.*, p.produto, p.categoria
        FROM movimentacoes m
        JOIN produtos p ON p.sku = m.sku
    """
    parametros = []

    if sku:
        sql += " WHERE m.sku = ?"
        parametros.append(sku)

    sql += " ORDER BY m.data_hora DESC, m.id_movimentacao DESC"

    if limite:
        sql += " LIMIT ?"
        parametros.append(int(limite))

    return _linhas(conexao.execute(sql, parametros))


def kpis(conexao):
    return dict(conexao.execute("SELECT * FROM vw_dashboard_kpis").fetchone())


def alertas(conexao):
    return _linhas(conexao.execute("SELECT * FROM vw_alertas_estoque"))


# ==========================================
# VALIDAÇÃO
# ==========================================

def _texto(dados, campo, rotulo, obrigatorio=True, maximo=150):
    valor = str(dados.get(campo) or "").strip()

    if obrigatorio and not valor:
        raise ErroDeNegocio(f"Informe {rotulo}.")

    if len(valor) > maximo:
        raise ErroDeNegocio(f"{rotulo.capitalize()} pode ter no máximo {maximo} caracteres.")

    return valor


def _inteiro(dados, campo, rotulo, minimo=0):
    try:
        valor = int(str(dados.get(campo)).strip())
    except (TypeError, ValueError):
        raise ErroDeNegocio(f"Informe {rotulo} como número inteiro.")

    if valor < minimo:
        raise ErroDeNegocio(f"{rotulo.capitalize()} não pode ser menor que {minimo}.")

    return valor


def _dinheiro(dados, campo, rotulo):
    try:
        valor = round(float(str(dados.get(campo)).replace(",", ".")), 2)
    except (TypeError, ValueError):
        raise ErroDeNegocio(f"Informe {rotulo} como valor numérico.")

    if valor < 0:
        raise ErroDeNegocio(f"{rotulo.capitalize()} não pode ser negativo.")

    return valor


def _dados_produto(conexao, dados):
    produto = {
        "produto": _texto(dados, "produto", "o nome do produto"),
        "categoria": _texto(dados, "categoria", "a categoria", maximo=60),
        "unidade": _texto(dados, "unidade", "a unidade", maximo=10).upper(),
        "id_fornecedor_padrao": _texto(dados, "id_fornecedor_padrao", "o fornecedor", maximo=15),
        "localizacao": _texto(dados, "localizacao", "a localização", obrigatorio=False, maximo=50),
        "estoque_minimo": _inteiro(dados, "estoque_minimo", "o estoque mínimo"),
        "estoque_maximo": _inteiro(dados, "estoque_maximo", "o estoque máximo", minimo=1),
        "custo_unitario_brl": _dinheiro(dados, "custo_unitario_brl", "o custo unitário"),
        "preco_venda_brl": _dinheiro(dados, "preco_venda_brl", "o preço de venda"),
    }

    if produto["unidade"] not in UNIDADES:
        raise ErroDeNegocio(f"Unidade inválida. Use uma de: {', '.join(UNIDADES)}.")

    if produto["estoque_maximo"] < produto["estoque_minimo"]:
        raise ErroDeNegocio("O estoque máximo deve ser maior ou igual ao mínimo.")

    existe = conexao.execute(
        "SELECT 1 FROM fornecedores WHERE id_fornecedor = ?", (produto["id_fornecedor_padrao"],)
    ).fetchone()

    if not existe:
        raise ErroDeNegocio("Fornecedor não encontrado.")

    return produto


# ==========================================
# ESCRITA
# ==========================================

def _agora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _inserir_movimentacao(conexao, produto, tipo, quantidade_com_sinal, documento, parceiro, responsavel):
    regra = TIPOS_MOVIMENTACAO[tipo]
    preco = produto["custo_unitario_brl"] if regra["preco"] == "custo" else produto["preco_venda_brl"]
    novo_id = _proximo_id(conexao, "movimentacoes", "id_movimentacao", "MOV-", 5)

    conexao.execute(
        """INSERT INTO movimentacoes (id_movimentacao, data_hora, tipo_movimentacao, sku, quantidade,
           unidade, valor_unitario_brl, valor_total_brl, documento_ref, parceiro_origem_destino, responsavel)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            novo_id, _agora(), tipo, produto["sku"], quantidade_com_sinal, produto["unidade"],
            preco, round(abs(quantidade_com_sinal) * preco, 2), documento or None, parceiro or None,
            responsavel or None
        )
    )

    return novo_id


def _atualizar_estoque(conexao, sku, novo_estoque, minimo):
    conexao.execute(
        "UPDATE produtos SET estoque_atual = ?, status_estoque = ? WHERE sku = ?",
        (novo_estoque, status_estoque(novo_estoque, minimo), sku)
    )


def criar_produto(conexao, dados):
    with _trava, conexao:
        produto = _dados_produto(conexao, dados)
        estoque_inicial = _inteiro(dados, "estoque_atual", "o estoque inicial")
        produto["sku"] = _proximo_id(conexao, "produtos", "sku", "SKU-", 4)
        produto["estoque_atual"] = 0
        produto["status_estoque"] = status_estoque(0, produto["estoque_minimo"])

        colunas = ", ".join(produto)
        conexao.execute(
            f"INSERT INTO produtos ({colunas}) VALUES ({', '.join('?' for _ in produto)})",
            list(produto.values())
        )

        # O estoque inicial entra como ajuste, para o histórico fechar com o saldo.
        if estoque_inicial:
            _inserir_movimentacao(
                conexao, produto, "Ajuste (Inventário)", estoque_inicial,
                "CADASTRO", "Estoque inicial", dados.get("responsavel")
            )
            _atualizar_estoque(conexao, produto["sku"], estoque_inicial, produto["estoque_minimo"])

        auditoria.registrar(conexao, "criar", "produto", produto["sku"],
                            depois={**produto, "estoque_atual": estoque_inicial})

    return buscar_produto(conexao, produto["sku"])


def atualizar_produto(conexao, sku, dados):
    with _trava, conexao:
        atual = buscar_produto(conexao, sku)
        produto = _dados_produto(conexao, dados)

        conexao.execute(
            f"UPDATE produtos SET {', '.join(f'{c} = ?' for c in produto)} WHERE sku = ?",
            [*produto.values(), sku]
        )

        # Mudar o estoque pela edição gera um ajuste de inventário com a diferença.
        if dados.get("estoque_atual") not in (None, ""):
            novo = _inteiro(dados, "estoque_atual", "o estoque atual")
            diferenca = novo - atual["estoque_atual"]

            if diferenca:
                _inserir_movimentacao(
                    conexao, {**atual, **produto, "sku": sku}, "Ajuste (Inventário)", diferenca,
                    "EDICAO", "Ajuste pela edição do produto", dados.get("responsavel")
                )
        else:
            novo = atual["estoque_atual"]

        _atualizar_estoque(conexao, sku, novo, produto["estoque_minimo"])

        campos_antes = {c: atual[c] for c in [*produto, "estoque_atual"]}
        antes, depois = auditoria.diferencas(campos_antes, {**produto, "estoque_atual": novo})
        if depois:
            auditoria.registrar(conexao, "editar", "produto", sku, antes, depois)

    return buscar_produto(conexao, sku)


def excluir_produto(conexao, sku):
    with _trava, conexao:
        excluido = buscar_produto(conexao, sku)

        movimentos = conexao.execute(
            "SELECT COUNT(*) FROM movimentacoes WHERE sku = ?", (sku,)
        ).fetchone()[0]

        if movimentos:
            raise ErroDeNegocio(
                f"Este produto tem {movimentos} movimentação(ões) e não pode ser excluído; "
                "o histórico precisa ser mantido.",
                409
            )

        conexao.execute("DELETE FROM produto_imagens WHERE sku = ?", (sku,))
        conexao.execute("DELETE FROM produtos WHERE sku = ?", (sku,))
        auditoria.registrar(conexao, "excluir", "produto", sku,
                            antes={k: excluido[k] for k in ("produto", "categoria", "estoque_atual", "custo_unitario_brl")})

    return True


def _registrar(conexao, dados, permitir_acima_do_maximo=False):
    """Registra sem abrir transação (quem chama controla)."""
    tipo = _texto(dados, "tipo_movimentacao", "o tipo da movimentação", maximo=35)

    if tipo not in TIPOS_MOVIMENTACAO:
        raise ErroDeNegocio(f"Tipo inválido. Use um de: {', '.join(TIPOS_MOVIMENTACAO)}.")

    produto = buscar_produto(conexao, _texto(dados, "sku", "o produto", maximo=15))

    try:
        quantidade = int(str(dados.get("quantidade")).strip())
    except (TypeError, ValueError):
        raise ErroDeNegocio("Informe a quantidade como número inteiro.")

    if quantidade == 0:
        raise ErroDeNegocio("A quantidade não pode ser zero.")

    sinal = TIPOS_MOVIMENTACAO[tipo]["sinal"]
    com_sinal = quantidade if sinal == 0 else sinal * abs(quantidade)
    novo_estoque = produto["estoque_atual"] + com_sinal

    if novo_estoque < 0:
        raise ErroDeNegocio(
            f"Estoque insuficiente: há {produto['estoque_atual']} {produto['unidade']} de {produto['produto']}."
        )

    if novo_estoque > produto["estoque_maximo"] and com_sinal > 0 and not permitir_acima_do_maximo:
        raise ErroDeNegocio(
            f"A entrada passaria do estoque máximo ({produto['estoque_maximo']} {produto['unidade']})."
        )

    novo_id = _inserir_movimentacao(
        conexao, produto, tipo, com_sinal,
        _texto(dados, "documento_ref", "o documento", obrigatorio=False, maximo=30),
        _texto(dados, "parceiro_origem_destino", "o parceiro", obrigatorio=False),
        _texto(dados, "responsavel", "o responsável", obrigatorio=False, maximo=100)
    )

    _atualizar_estoque(conexao, produto["sku"], novo_estoque, produto["estoque_minimo"])

    auditoria.registrar(conexao, "movimentar", "movimentacao", novo_id,
                        antes={"sku": produto["sku"], "estoque": produto["estoque_atual"]},
                        depois={"sku": produto["sku"], "estoque": novo_estoque, "tipo": tipo, "quantidade": com_sinal})

    return dict(conexao.execute(
    """SELECT m.*, p.produto, p.categoria FROM movimentacoes m
       JOIN produtos p ON p.sku = m.sku WHERE m.id_movimentacao = ?""",
    (novo_id,)
    ).fetchone())


def registrar_movimentacao(conexao, dados):
    with _trava, conexao:
        return _registrar(conexao, dados)


def criar_fornecedor(conexao, dados):
    with _trava, conexao:
        cnpj = _texto(dados, "cnpj", "o CNPJ", maximo=20)

        if not re.fullmatch(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}", cnpj):
            raise ErroDeNegocio("CNPJ deve estar no formato 00.000.000/0000-00.")

        if conexao.execute("SELECT 1 FROM fornecedores WHERE cnpj = ?", (cnpj,)).fetchone():
            raise ErroDeNegocio("Já existe um fornecedor com este CNPJ.", 409)

        email = _texto(dados, "email", "o e-mail", obrigatorio=False, maximo=120)
        if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise ErroDeNegocio("E-mail inválido.")

        fornecedor = {
            "id_fornecedor": _proximo_id(conexao, "fornecedores", "id_fornecedor", "FOR-", 3),
            "razao_social": _texto(dados, "razao_social", "a razão social"),
            "cnpj": cnpj,
            "contato_principal": _texto(dados, "contato_principal", "o contato", obrigatorio=False, maximo=100),
            "telefone": _texto(dados, "telefone", "o telefone", obrigatorio=False, maximo=25),
            "email": email,
            "cidade_uf": _texto(dados, "cidade_uf", "a cidade/UF", obrigatorio=False, maximo=80),
            "lead_time_dias": _inteiro(dados, "lead_time_dias", "o prazo de entrega", minimo=1)
            if dados.get("lead_time_dias") not in (None, "") else 3,
        }

        conexao.execute(
            f"INSERT INTO fornecedores ({', '.join(fornecedor)}) VALUES ({', '.join('?' for _ in fornecedor)})",
            list(fornecedor.values())
        )
        auditoria.registrar(conexao, "criar", "fornecedor", fornecedor["id_fornecedor"], depois=fornecedor)

    return {**fornecedor, "total_produtos": 0}


def exportar_copia_js(destino, conexao=None):
    """Gera Frontend/data/base.js: cópia do banco para usar com o servidor desligado."""
    import json

    propria = conexao is None
    conexao = conexao or conectar()

    try:
        dados = {
            "geradoEm": _agora(),
            "produtos": listar_produtos(conexao),
            "fornecedores": listar_fornecedores(conexao),
            "movimentacoes": listar_movimentacoes(conexao)
        }
    finally:
        if propria:
            conexao.close()

    conteudo = (
        "// Cópia do banco (somente leitura), usada quando o servidor Python está desligado.\n"
        "// Gerada por: python server.py --exportar-copia\n"
        "window.SMART_STOCK_BASE = " + json.dumps(dados, ensure_ascii=False, separators=(",", ":")) + ";\n"
    )

    Path(destino).write_text(conteudo, encoding="utf-8")
    return destino
