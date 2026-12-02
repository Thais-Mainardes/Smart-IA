# ==========================================
# SMART STOCK MANAGER
# Exportação de pedidos e relatórios (Excel e PDF)
# ==========================================

from datetime import datetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


AZUL = "1D4ED8"
CINZA = "64748B"
FORMATO_REAL = 'R$ #,##0.00'

_borda = Border(bottom=Side(style="thin", color="E2E8F3"))


def _real(valor):
    texto = f"{float(valor):,.2f}"
    return "R$ " + texto.replace(",", "X").replace(".", ",").replace("X", ".")


def _data_br(texto):
    if not texto:
        return "—"
    try:
        return datetime.strptime(str(texto)[:19], "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return datetime.strptime(str(texto)[:10], "%Y-%m-%d").strftime("%d/%m/%Y")


# ==========================================
# EXCEL
# ==========================================

def _cabecalho(planilha, titulo, subtitulo, colunas, larguras):
    planilha["A1"] = titulo
    planilha["A1"].font = Font(size=16, bold=True, color="0F172A")
    planilha["A2"] = subtitulo
    planilha["A2"].font = Font(size=10, color=CINZA)

    for indice, nome in enumerate(colunas, start=1):
        celula = planilha.cell(row=4, column=indice, value=nome)
        celula.font = Font(bold=True, color="FFFFFF")
        celula.fill = PatternFill("solid", fgColor=AZUL)
        celula.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        planilha.column_dimensions[get_column_letter(indice)].width = larguras[indice - 1]

    planilha.row_dimensions[4].height = 30
    planilha.freeze_panes = "A5"


def _linhas(planilha, linhas, formatos=None, inicio=5):
    formatos = formatos or {}
    for i, linha in enumerate(linhas):
        for j, valor in enumerate(linha, start=1):
            celula = planilha.cell(row=inicio + i, column=j, value=valor)
            celula.border = _borda
            if j in formatos:
                celula.number_format = formatos[j]
    return inicio + len(linhas)


def pedido_xlsx(pedido):
    livro = Workbook()
    folha = livro.active
    folha.title = pedido["id_pedido"]

    _cabecalho(
        folha,
        f"Pedido de compra {pedido['id_pedido']}",
        f"{pedido['fornecedor']} · CNPJ {pedido['cnpj']} · status {pedido['status']} · emitido em {_data_br(pedido['criado_em'])}",
        ["SKU", "Produto", "Unidade", "Quantidade", "Custo unitário", "Total"],
        [12, 52, 10, 12, 16, 16]
    )

    fim = _linhas(folha, [
        [i["sku"], i["produto"], i["unidade"], i["quantidade"], i["custo_unitario_brl"],
         f"=D{5 + n}*E{5 + n}"]
        for n, i in enumerate(pedido["itens"])
    ], {5: FORMATO_REAL, 6: FORMATO_REAL})

    folha.cell(row=fim, column=5, value="Total").font = Font(bold=True)
    total = folha.cell(row=fim, column=6, value=f"=SUM(F5:F{fim - 1})")
    total.font = Font(bold=True)
    total.number_format = FORMATO_REAL

    saida = BytesIO()
    livro.save(saida)
    return saida.getvalue()


def relatorio_xlsx(relatorio, previsao):
    livro = Workbook()
    data = _data_br(relatorio["data_referencia"])

    # --- Curva ABC
    abc = livro.active
    abc.title = "Curva ABC"
    _cabecalho(abc, "Curva ABC de consumo", f"Valor consumido = saídas × custo · referência {data}",
               ["Posição", "SKU", "Produto", "Categoria", "Valor consumido", "% do total", "% acumulado", "Classe"],
               [9, 12, 50, 24, 18, 11, 12, 8])
    fim = _linhas(abc, [
        [i["posicao"], i["sku"], i["produto"], i["categoria"], i["valor_consumido_brl"],
         i["percentual"] / 100, i["percentual_acumulado"] / 100, i["classe"]]
        for i in relatorio["abc"]["itens"]
    ], {5: FORMATO_REAL, 6: "0.0%", 7: "0.0%"})

    grafico = LineChart()
    grafico.title = "Curva ABC (% acumulado)"
    grafico.y_axis.title = "% acumulado"
    grafico.y_axis.number_format = "0%"
    grafico.add_data(Reference(abc, min_col=7, min_row=4, max_row=fim - 1), titles_from_data=True)
    grafico.height, grafico.width = 8, 18
    abc.add_chart(grafico, "J4")

    # --- Giro por categoria
    giro = livro.create_sheet("Giro e cobertura")
    _cabecalho(giro, "Giro e cobertura por categoria",
               f"Últimos {relatorio['giro']['janela_dias']} dias · referência {data}",
               ["Categoria", "Produtos", "Valor em estoque", "Saídas no período (custo)", "Giro anual (vezes)", "Cobertura (dias)"],
               [28, 10, 18, 22, 16, 16])
    fim_giro = _linhas(giro, [
        [c["categoria"], c["produtos"], c["estoque_brl"], c["saidas_periodo_brl"], c["giro_anual"], c["cobertura_dias"]]
        for c in relatorio["giro"]["categorias"]
    ], {3: FORMATO_REAL, 4: FORMATO_REAL, 5: "0.00"})

    barras = BarChart()
    barras.type = "bar"
    barras.title = "Giro anual por categoria"
    barras.add_data(Reference(giro, min_col=5, min_row=4, max_row=fim_giro - 1), titles_from_data=True)
    barras.set_categories(Reference(giro, min_col=1, min_row=5, max_row=fim_giro - 1))
    barras.height, barras.width = 8, 16
    giro.add_chart(barras, "H4")

    # --- Estoque parado
    parado = livro.create_sheet("Estoque parado")
    _cabecalho(parado, "Estoque parado",
               f"Sem saídas nos últimos {relatorio['parado']['janela_dias']} dias · {_real(relatorio['parado']['valor_parado_brl'])} "
               f"({relatorio['parado']['percentual_do_estoque']}% do estoque)",
               ["SKU", "Produto", "Categoria", "Estoque", "Unidade", "Valor parado", "Última saída", "Dias sem saída"],
               [12, 50, 24, 10, 9, 16, 14, 14])
    _linhas(parado, [
        [i["sku"], i["produto"], i["categoria"], i["estoque_atual"], i["unidade"], i["valor_brl"],
         _data_br(i["ultima_saida"]) if i["ultima_saida"] else "nunca", i["dias_sem_saida"]]
        for i in relatorio["parado"]["itens"]
    ], {6: FORMATO_REAL})

    # --- Previsão de compras
    prev = livro.create_sheet("Previsão de compras")
    _cabecalho(prev, "Previsão de demanda e ponto de pedido",
               f"Demanda média dos últimos {previsao['janela_dias']} dias · referência {_data_br(previsao['data_referencia'])}",
               ["SKU", "Produto", "Fornecedor", "Estoque", "Demanda/dia", "Ponto de pedido", "Cobertura (dias)",
                "Ruptura prevista", "Comprar até", "Situação", "Qtd. sugerida", "Custo sugerido"],
               [12, 44, 30, 9, 12, 14, 14, 15, 13, 16, 13, 16])
    rotulos = {"sem_estoque": "Sem estoque", "comprar_agora": "Comprar agora", "comprar_em_breve": "Comprar em breve",
               "ok": "OK", "sem_giro": "Sem giro"}
    _linhas(prev, [
        [i["sku"], i["produto"], i["fornecedor"], i["estoque_atual"], i["demanda_diaria"], i["ponto_pedido"],
         i["cobertura_dias"], _data_br(i["ruptura_prevista"]) if i["ruptura_prevista"] else "—",
         _data_br(i["comprar_ate"]) if i["comprar_ate"] else "—", rotulos[i["situacao"]],
         i["quantidade_sugerida"], i["custo_sugerido_brl"]]
        for i in previsao["itens"]
    ], {12: FORMATO_REAL})

    saida = BytesIO()
    livro.save(saida)
    return saida.getvalue()


# ==========================================
# PDF
# ==========================================

def _estilos():
    base = getSampleStyleSheet()
    return {
        "titulo": ParagraphStyle("titulo", parent=base["Title"], fontSize=18, leading=22, alignment=0,
                                 textColor=colors.HexColor("#0F172A"), spaceAfter=4),
        "sub": ParagraphStyle("sub", parent=base["Normal"], fontSize=9, textColor=colors.HexColor("#" + CINZA)),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontSize=12, textColor=colors.HexColor("#" + AZUL),
                             spaceBefore=10, spaceAfter=6),
        "celula": ParagraphStyle("celula", parent=base["Normal"], fontSize=8, leading=10),
    }


def _tabela(dados, larguras, alinhar_direita=()):
    tabela = Table(dados, colWidths=larguras, repeatRows=1)
    estilo = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#" + AZUL)),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, colors.HexColor("#E2E8F3")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for coluna in alinhar_direita:
        estilo.append(("ALIGN", (coluna, 0), (coluna, -1), "RIGHT"))
    tabela.setStyle(TableStyle(estilo))
    return tabela


def _rodape(canvas, documento):
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.HexColor("#" + CINZA))
    canvas.drawString(documento.leftMargin, 10 * mm, "Smart Stock Manager")
    canvas.drawRightString(documento.pagesize[0] - documento.rightMargin, 10 * mm, f"Página {documento.page}")
    canvas.restoreState()


def pedido_pdf(pedido):
    saida = BytesIO()
    documento = SimpleDocTemplate(saida, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm,
                                  topMargin=16 * mm, bottomMargin=18 * mm,
                                  title=f"Pedido {pedido['id_pedido']}")
    e = _estilos()

    conteudo = [
        Paragraph(f"Pedido de compra {pedido['id_pedido']}", e["titulo"]),
        Paragraph(f"Emitido em {_data_br(pedido['criado_em'])} por {pedido.get('criado_por') or '—'} · "
                  f"Status: <b>{pedido['status']}</b>", e["sub"]),
        Spacer(1, 8),
        Paragraph("Fornecedor", e["h2"]),
        Paragraph(f"<b>{pedido['fornecedor']}</b> · CNPJ {pedido['cnpj']}<br/>"
                  f"Contato: {pedido.get('contato_principal') or '—'} · {pedido.get('telefone') or '—'} · "
                  f"{pedido.get('email_fornecedor') or '—'}<br/>"
                  f"Prazo de entrega informado: {pedido['lead_time_dias']} dias", e["celula"]),
        Paragraph("Itens", e["h2"]),
    ]

    dados = [["SKU", "Produto", "Un.", "Qtd.", "Custo unit.", "Total"]]
    for item in pedido["itens"]:
        dados.append([item["sku"], Paragraph(item["produto"], e["celula"]), item["unidade"],
                      str(item["quantidade"]), _real(item["custo_unitario_brl"]), _real(item["total_brl"])])
    dados.append(["", "", "", "", "Total", _real(pedido["total_brl"])])

    tabela = _tabela(dados, [20 * mm, 78 * mm, 12 * mm, 14 * mm, 24 * mm, 26 * mm], alinhar_direita=(3, 4, 5))
    tabela.setStyle(TableStyle([("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                                ("LINEABOVE", (0, -1), (-1, -1), 0.8, colors.HexColor("#0F172A"))]))
    conteudo.append(tabela)

    if pedido.get("observacao"):
        conteudo += [Spacer(1, 8), Paragraph(f"Observação: {pedido['observacao']}", e["sub"])]

    documento.build(conteudo, onFirstPage=_rodape, onLaterPages=_rodape)
    return saida.getvalue()


def relatorio_pdf(relatorio, previsao):
    saida = BytesIO()
    documento = SimpleDocTemplate(saida, pagesize=landscape(A4), leftMargin=14 * mm, rightMargin=14 * mm,
                                  topMargin=14 * mm, bottomMargin=16 * mm, title="Relatório de estoque")
    e = _estilos()
    abc = relatorio["abc"]["resumo"]
    parado = relatorio["parado"]

    conteudo = [
        Paragraph("Relatório de gestão do estoque", e["titulo"]),
        Paragraph(f"Referência {_data_br(relatorio['data_referencia'])} · valor em estoque (custo) "
                  f"{_real(relatorio['valor_estoque_brl'])}", e["sub"]),
        Paragraph("Curva ABC", e["h2"]),
        _tabela(
            [["Classe", "Produtos", "% dos produtos", "Valor consumido", "% do valor"]] +
            [[c, str(abc[c]["produtos"]), f"{abc[c]['percentual_produtos']}%", _real(abc[c]["valor_brl"]),
              f"{abc[c]['percentual_valor']}%"] for c in "ABC"],
            [22 * mm, 24 * mm, 30 * mm, 40 * mm, 26 * mm], alinhar_direita=(1, 2, 3, 4)
        ),
        Paragraph("Giro e cobertura por categoria", e["h2"]),
        _tabela(
            [["Categoria", "Produtos", "Valor em estoque", f"Saídas ({relatorio['giro']['janela_dias']} dias)",
              "Giro anual", "Cobertura (dias)"]] +
            [[c["categoria"], str(c["produtos"]), _real(c["estoque_brl"]), _real(c["saidas_periodo_brl"]),
              f"{c['giro_anual']:.2f}×" if c["giro_anual"] is not None else "—",
              str(c["cobertura_dias"]) if c["cobertura_dias"] is not None else "—"]
             for c in relatorio["giro"]["categorias"]],
            [60 * mm, 22 * mm, 36 * mm, 40 * mm, 26 * mm, 30 * mm], alinhar_direita=(1, 2, 3, 4, 5)
        ),
        Paragraph(f"Compras recomendadas ({sum(1 for i in previsao['itens'] if i['quantidade_sugerida'])} itens)", e["h2"]),
    ]

    rotulos = {"sem_estoque": "Sem estoque", "comprar_agora": "Comprar agora", "comprar_em_breve": "Em breve"}
    compras = [i for i in previsao["itens"] if i["quantidade_sugerida"]]
    conteudo.append(_tabela(
        [["SKU", "Produto", "Fornecedor", "Estoque", "Demanda/dia", "Comprar até", "Situação", "Qtd.", "Custo"]] +
        [[i["sku"], Paragraph(i["produto"], e["celula"]), Paragraph(i["fornecedor"] or "—", e["celula"]),
          str(i["estoque_atual"]), f"{i['demanda_diaria']:.2f}", _data_br(i["comprar_ate"]) if i["comprar_ate"] else "—",
          rotulos.get(i["situacao"], i["situacao"]), str(i["quantidade_sugerida"]), _real(i["custo_sugerido_brl"])]
         for i in compras],
        [18 * mm, 70 * mm, 50 * mm, 16 * mm, 20 * mm, 22 * mm, 24 * mm, 14 * mm, 28 * mm],
        alinhar_direita=(3, 4, 7, 8)
    ))

    conteudo += [
        Paragraph(f"Estoque parado — {_real(parado['valor_parado_brl'])} ({parado['percentual_do_estoque']}% do estoque) "
                  f"sem saídas em {parado['janela_dias']} dias · 15 maiores valores", e["h2"]),
        _tabela(
            [["SKU", "Produto", "Categoria", "Estoque", "Valor parado", "Última saída"]] +
            [[i["sku"], Paragraph(i["produto"], e["celula"]), i["categoria"], f"{i['estoque_atual']} {i['unidade']}",
              _real(i["valor_brl"]), _data_br(i["ultima_saida"]) if i["ultima_saida"] else "nunca"]
             for i in parado["itens"][:15]],
            [18 * mm, 90 * mm, 50 * mm, 24 * mm, 30 * mm, 28 * mm], alinhar_direita=(3, 4)
        )
    ]

    documento.build(conteudo, onFirstPage=_rodape, onLaterPages=_rodape)
    return saida.getvalue()
