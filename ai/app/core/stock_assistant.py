# ==========================================
# SMART AI ASSISTANT
# Modo local com conhecimento do estoque
# ==========================================
#
# Responde perguntas sobre o estoque sem precisar da OpenAI.
# Se a pergunta não for sobre o estoque, usa o assistente
# original (app/core/assistant.py).

import unicodedata

from app.core.assistant import responder as responder_geral
from app.core.stock_analysis import (
    formatar_numero,
    normalizar_movimentacoes,
    normalizar_produtos,
    resumo_estoque
)


def _sem_acento(texto):
    texto = unicodedata.normalize("NFD", str(texto).lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def _contem(mensagem, palavras):
    return any(palavra in mensagem for palavra in palavras)


def _data_curta(texto):
    if not texto:
        return "agora"
    ano, mes, dia = texto.split("-")
    return f"{dia}/{mes}"


def responder_estoque(mensagem, produtos=None, movimentacoes=None, hoje=None):
    produtos_originais = list(produtos or [])
    movimentacoes_originais = list(movimentacoes or [])
    produtos = normalizar_produtos(produtos)
    movimentacoes = normalizar_movimentacoes(movimentacoes)
    texto = _sem_acento(mensagem)

    if not produtos:
        return responder_geral(mensagem)

    resumo = resumo_estoque(produtos, movimentacoes, hoje)

    # Produto citado pelo nome ou código
    candidatos = [
        p for p in resumo["produtos"]
        if _sem_acento(p["nome"]) in texto
        or (p["codigo"] and _sem_acento(p["codigo"]) in texto)
    ]
    citado = max(candidatos, key=lambda p: len(p["nome"])) if candidatos else None

    # Ponto de pedido / quando comprar (usa o prazo de cada fornecedor)
    tem_dados_do_banco = bool(produtos_originais) and "lead_time_dias" in produtos_originais[0]
    if tem_dados_do_banco and _contem(texto, ["quando comprar", "quando devo comprar", "ponto de pedido", "data limite", "prazo de compra", "pedido de compra", "previsao de compra", "comprar ate"]):
        from app.core import forecast

        previsao = forecast.prever(produtos_originais, movimentacoes_originais, hoje=hoje)
        a_comprar = [i for i in previsao["itens"] if i["quantidade_sugerida"]]

        if citado:
            item = next(i for i in previsao["itens"] if i["sku"] == citado["codigo"])
            if not item["demanda_diaria"]:
                return f"{item['produto']} não teve saídas nos últimos 90 dias; não há previsão de compra."
            return (
                f"{item['produto']}: demanda de {item['demanda_diaria']:.2f} {item['unidade']}/dia, ponto de pedido "
                f"{item['ponto_pedido']} e estoque {item['estoque_atual']}. Cobertura de {item['cobertura_dias']:.0f} dias; "
                f"com {item['prazo_dias']} dias de entrega da {item['fornecedor']}, comprar até "
                f"{_data_curta(item['comprar_ate'])}."
            )

        if not a_comprar:
            return "Nenhum produto atingiu o ponto de pedido."

        linhas = [f"{len(a_comprar)} itens atingiram o ponto de pedido. Os prazos mais curtos:"]
        for item in sorted(a_comprar, key=lambda i: i["comprar_ate"] or "9999")[:8]:
            linhas.append(
                f"• {item['produto']}: comprar {item['quantidade_sugerida']} {item['unidade']} até "
                f"{_data_curta(item['comprar_ate'])} ({item['fornecedor']}, {item['prazo_dias']} dias)"
            )
        linhas.append("Na tela Compras dá para gerar os pedidos por fornecedor.")
        return "\n".join(linhas)

    # Reposição / estoque baixo
    if _contem(texto, ["repor", "reposicao", "comprar", "compra", "estoque baixo", "acabando", "falta", "faltando", "minimo", "critico", "alerta"]) and not citado:
        criticos = sorted(
            (p for p in resumo["produtos"] if p["status"] == "Crítico"),
            key=lambda p: p["estoque"] / max(p["minimo"], 1)
        )
        baixos = sorted(
            (p for p in resumo["produtos"] if p["status"] == "Estoque baixo"),
            key=lambda p: p["estoque"] / max(p["minimo"], 1)
        )

        if not criticos and not baixos:
            return "Nenhum produto precisa de reposição agora: todos estão acima do estoque mínimo."

        def linha(p):
            return (
                f"• {p['nome']}: {formatar_numero(p['estoque'])} {p['unidade']} "
                f"(mín. {formatar_numero(p['minimo'])}) → comprar {p['reposicao']}"
            )

        linhas = [f"{len(criticos)} produto(s) crítico(s) e {len(baixos)} com estoque baixo."]
        if criticos:
            linhas.append("Críticos (até 35% do mínimo):")
            linhas += [linha(p) for p in criticos[:8]]
            if len(criticos) > 8:
                linhas.append(f"…e mais {len(criticos) - 8}.")
        if baixos:
            linhas.append("Estoque baixo:")
            linhas += [linha(p) for p in baixos[:5]]
            if len(baixos) > 5:
                linhas.append(f"…e mais {len(baixos) - 5}.")
        linhas.append("A sugestão de compra leva o produto ao estoque máximo.")
        return "\n".join(linhas)

    # Previsão de ruptura
    if _contem(texto, ["previsao", "acabar", "acaba", "ruptura", "quando", "dias"]):
        alvos = [citado] if citado else [p for p in resumo["produtos"] if p["dias_ate_acabar"] is not None]

        if not alvos or all(p["dias_ate_acabar"] is None for p in alvos):
            return "Não houve saídas nos últimos 90 dias, então não dá para prever quando o estoque acaba."

        alvos = sorted(
            (p for p in alvos if p["dias_ate_acabar"] is not None),
            key=lambda p: p["dias_ate_acabar"]
        )
        linhas = ["Previsão no ritmo de saídas dos últimos 90 dias:"]
        linhas += [f"• {p['nome']}: cerca de {p['dias_ate_acabar']} dia(s)" for p in alvos[:5]]
        return "\n".join(linhas)

    # Produto específico
    if citado:
        partes = [
            f"{citado['nome']} ({citado['codigo']}) tem {formatar_numero(citado['estoque'])} {citado['unidade']} em estoque",
            f"mínimo de {formatar_numero(citado['minimo'])}",
            f"status: {citado['status']}"
        ]
        resposta = ", ".join(partes) + "."
        if citado["reposicao"] and citado["status"] != "Normal":
            resposta += f" Sugestão: comprar {citado['reposicao']} para chegar ao estoque máximo."
        if citado["dias_ate_acabar"] is not None:
            resposta += f" No ritmo atual, dura cerca de {citado['dias_ate_acabar']} dia(s)."
        return resposta

    # Categorias
    if "categoria" in texto:
        linhas = ["Itens em estoque por categoria:"]
        linhas += [f"• {nome}: {formatar_numero(itens)}" for nome, itens in resumo["categorias"].items()]
        return "\n".join(linhas)

    # Movimentações
    if _contem(texto, ["movimenta", "entrada", "saida", "vendeu", "saiu"]):
        saldo = resumo["entradas_ano"] - resumo["saidas_ano"]
        return (
            f"Em {resumo['data'][-4:]}: {formatar_numero(resumo['entradas_ano'])} itens entraram e "
            f"{formatar_numero(resumo['saidas_ano'])} saíram (saldo {'+' if saldo >= 0 else ''}{formatar_numero(saldo)})."
        )

    # Resumo geral
    if _contem(texto, ["resumo", "visao geral", "como esta o estoque", "situacao", "estoque", "relatorio"]):
        criticos = [p for p in resumo["produtos"] if p["status"] == "Crítico"]
        baixos = [p for p in resumo["produtos"] if p["status"] == "Estoque baixo"]
        resposta = (
            f"Hoje há {formatar_numero(resumo['total_itens'])} itens em {resumo['total_produtos']} produtos. "
        )
        if criticos or baixos:
            resposta += f"{len(criticos)} estão críticos e {len(baixos)} com estoque baixo."
            if criticos:
                resposta += " Mais urgentes: " + ", ".join(p["nome"] for p in criticos[:3]) + "."
        else:
            resposta += "Nenhum produto está no mínimo ou abaixo."
        return resposta

    # Ajuda específica do sistema
    if _contem(texto, ["ajuda", "o que voce faz", "o que voce sabe"]):
        return (
            "Posso responder sobre o estoque: resumo geral, o que repor, "
            "quanto há de um produto, previsão de quando algo acaba, "
            "estoque por categoria e movimentações do ano."
        )

    return responder_geral(mensagem)
