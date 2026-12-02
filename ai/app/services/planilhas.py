# ==========================================
# SMART STOCK MANAGER — importar e exportar produtos (Excel/CSV)
# ==========================================
#
# Exportar: todos os produtos numa planilha (abre direto no Excel).
# Importar: a mesma planilha (ou um CSV) de volta. Linha com SKU existente atualiza o produto;
# linha sem SKU (ou com SKU novo) cria. Primeiro tudo é validado (prévia); só grava se
# nenhuma linha tiver erro — ou entra tudo, ou nada.

import csv
import io
import unicodedata

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

from app.database import stock_db
from app.database.stock_db import UNIDADES, ErroDeNegocio

# (cabeçalho, campo no sistema, largura)
COLUNAS = [
    ("SKU", "sku", 11),
    ("Produto", "produto", 42),
    ("Categoria", "categoria", 24),
    ("Unidade", "unidade", 9),
    ("Fornecedor (código)", "id_fornecedor_padrao", 18),
    ("Localização", "localizacao", 22),
    ("Estoque mínimo", "estoque_minimo", 14),
    ("Estoque máximo", "estoque_maximo", 14),
    ("Custo unitário (R$)", "custo_unitario_brl", 16),
    ("Preço de venda (R$)", "preco_venda_brl", 16),
    ("Estoque atual", "estoque_atual", 13),
]

LIMITE_LINHAS = 5000


def _chave(texto):
    texto = unicodedata.normalize("NFD", str(texto or "").strip().lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn").replace("(r$)", "").replace("(codigo)", "").strip()


APELIDOS = {_chave(cabecalho): campo for cabecalho, campo, _ in COLUNAS}
APELIDOS.update({_chave(campo): campo for _, campo, _ in COLUNAS})
APELIDOS.update({"fornecedor": "id_fornecedor_padrao", "minimo": "estoque_minimo", "maximo": "estoque_maximo",
                 "custo": "custo_unitario_brl", "preco": "preco_venda_brl", "preco de venda": "preco_venda_brl",
                 "estoque": "estoque_atual", "codigo": "sku", "nome": "produto", "local": "localizacao"})


# ---------- Exportar ----------

def _cabecalho(planilha):
    azul = PatternFill("solid", fgColor="1D4ED8")
    for coluna, (titulo, _campo, largura) in enumerate(COLUNAS, start=1):
        celula = planilha.cell(row=1, column=coluna, value=titulo)
        celula.font = Font(bold=True, color="FFFFFF")
        celula.fill = azul
        celula.alignment = Alignment(vertical="center")
        planilha.column_dimensions[celula.column_letter].width = largura
    planilha.freeze_panes = "A2"
    planilha.row_dimensions[1].height = 22


def _instrucoes(arquivo, fornecedores):
    aba = arquivo.create_sheet("Como preencher")
    linhas = [
        ("Como importar produtos no Smart Stock",),
        ("",),
        ("• Linha com SKU já cadastrado: atualiza o produto (o estoque diferente vira um ajuste de inventário).",),
        ("• Linha sem SKU: cria um produto novo (o SKU é gerado pelo sistema).",),
        ("• Antes de gravar, o sistema mostra uma prévia com os erros de cada linha. Nada é gravado se houver erro.",),
        (f"• Unidades aceitas: {', '.join(UNIDADES)}.",),
        ("• Valores com vírgula ou ponto: 12,50 ou 12.50.",),
        ("",),
        ("Fornecedores cadastrados (use o código na coluna Fornecedor):",),
    ] + [(f"{f['id_fornecedor']} — {f['razao_social']}",) for f in fornecedores]
    for linha in linhas:
        aba.append(linha)
    aba["A1"].font = Font(bold=True, size=13)
    aba.column_dimensions["A"].width = 100


def exportar_produtos(produtos, fornecedores):
    arquivo = Workbook()
    planilha = arquivo.active
    planilha.title = "Produtos"
    _cabecalho(planilha)
    for p in produtos:
        planilha.append([p.get(campo) for _t, campo, _l in COLUNAS])
    for linha in planilha.iter_rows(min_row=2, min_col=9, max_col=10):
        for celula in linha:
            celula.number_format = '"R$" #,##0.00'
    planilha.auto_filter.ref = planilha.dimensions
    _instrucoes(arquivo, fornecedores)
    saida = io.BytesIO()
    arquivo.save(saida)
    return saida.getvalue()


def modelo(fornecedores):
    arquivo = Workbook()
    planilha = arquivo.active
    planilha.title = "Produtos"
    _cabecalho(planilha)
    planilha.append(["", "Exemplo: Fita Adesiva 48mm", "Embalagens & Logística", "UN",
                     fornecedores[0]["id_fornecedor"] if fornecedores else "FOR-001", "Corredor C-01", 20, 100, 4.5, 7.9, 0])
    lista = DataValidation(type="list", formula1=f'"{",".join(UNIDADES)}"', allow_blank=False)
    planilha.add_data_validation(lista)
    lista.add("D2:D5000")
    _instrucoes(arquivo, fornecedores)
    saida = io.BytesIO()
    arquivo.save(saida)
    return saida.getvalue()


# ---------- Ler ----------

def ler(conteudo, nome_arquivo):
    """Devolve a lista de linhas como {campo: valor, "_linha": n}."""
    nome = (nome_arquivo or "").lower()
    if nome.endswith(".csv") or nome.endswith(".txt"):
        try:
            texto = conteudo.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = conteudo.decode("latin-1")
        separador = ";" if texto.split("\n", 1)[0].count(";") >= texto.split("\n", 1)[0].count(",") else ","
        tabela = list(csv.reader(io.StringIO(texto), delimiter=separador))
    elif nome.endswith(".xlsx") or nome.endswith(".xlsm"):
        try:
            arquivo = load_workbook(io.BytesIO(conteudo), read_only=True, data_only=True)
        except Exception as erro:
            raise ErroDeNegocio(f"Não foi possível abrir a planilha: {erro}")
        planilha = arquivo["Produtos"] if "Produtos" in arquivo.sheetnames else arquivo.worksheets[0]
        tabela = [["" if v is None else v for v in linha] for linha in planilha.iter_rows(values_only=True)]
    else:
        raise ErroDeNegocio("Envie um arquivo .xlsx ou .csv.")

    tabela = [linha for linha in tabela if any(str(v).strip() for v in linha)]
    if not tabela:
        raise ErroDeNegocio("A planilha está vazia.")

    campos = [APELIDOS.get(_chave(c)) for c in tabela[0]]
    obrigatorios = {"produto", "categoria", "unidade", "id_fornecedor_padrao", "estoque_minimo",
                    "estoque_maximo", "custo_unitario_brl", "preco_venda_brl"}
    faltando = obrigatorios - set(campos)
    if faltando:
        nomes = [t for t, c, _ in COLUNAS if c in faltando]
        raise ErroDeNegocio(f"Faltam colunas na planilha: {', '.join(nomes)}. Baixe o modelo para ver o formato.")
    if len(tabela) - 1 > LIMITE_LINHAS:
        raise ErroDeNegocio(f"Importe no máximo {LIMITE_LINHAS} produtos por vez.")

    linhas = []
    for numero, valores in enumerate(tabela[1:], start=2):
        dados = {"_linha": numero}
        for campo, valor in zip(campos, valores):
            if campo:
                if isinstance(valor, float) and valor.is_integer() and campo not in ("custo_unitario_brl", "preco_venda_brl"):
                    valor = int(valor)
                dados[campo] = "" if valor is None else str(valor).strip()
        linhas.append(dados)
    return linhas


# ---------- Importar ----------

def importar(conexao, linhas, confirmar=False):
    """
    Valida todas as linhas. Com confirmar=True e nenhum erro, grava tudo.
    Retorna {criar, atualizar, erros: [{linha, sku, produto, erro}], gravado}.
    """
    fornecedores = stock_db.listar_fornecedores(conexao)
    por_nome = {_chave(f["razao_social"]): f["id_fornecedor"] for f in fornecedores}
    existentes = {p["sku"]: p for p in stock_db.listar_produtos(conexao)}

    plano, erros, vistos = [], [], set()
    for dados in linhas:
        sku = str(dados.get("sku") or "").strip().upper()
        if dados.get("id_fornecedor_padrao") and _chave(dados["id_fornecedor_padrao"]) in por_nome:
            dados["id_fornecedor_padrao"] = por_nome[_chave(dados["id_fornecedor_padrao"])]
        try:
            if sku and sku in vistos:
                raise ErroDeNegocio(f"O SKU {sku} aparece mais de uma vez na planilha.")
            stock_db._dados_produto(conexao, dados)
            if str(dados.get("estoque_atual", "")).strip() != "":
                stock_db._inteiro(dados, "estoque_atual", "o estoque atual")
            acao = "atualizar" if sku in existentes else "criar"
            plano.append((acao, sku, dados))
            vistos.add(sku)
        except ErroDeNegocio as erro:
            erros.append({"linha": dados["_linha"], "sku": sku or None, "produto": dados.get("produto"), "erro": str(erro)})

    resumo = {
        "criar": sum(1 for a, *_ in plano if a == "criar"),
        "atualizar": sum(1 for a, *_ in plano if a == "atualizar"),
        "erros": erros,
        "gravado": False,
    }

    if not confirmar or erros or not plano:
        return resumo

    for acao, sku, dados in plano:
        dados = {k: v for k, v in dados.items() if k != "_linha"}
        if acao == "atualizar":
            if str(dados.get("estoque_atual", "")).strip() == "":
                dados.pop("estoque_atual", None)
            stock_db.atualizar_produto(conexao, sku, dados)
        else:
            dados.setdefault("estoque_atual", 0)
            if str(dados["estoque_atual"]).strip() == "":
                dados["estoque_atual"] = 0
            stock_db.criar_produto(conexao, dados)

    resumo["gravado"] = True
    return resumo
