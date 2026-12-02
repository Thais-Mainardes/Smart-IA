# ==========================================
# SMART AI — serviço de conversa
# ==========================================
#
# Dois modos, com a mesma interface:
#   local   motor próprio em Python (app/core/smart_ai.py), gratuito e sem internet
#   openai  o modelo consulta o banco chamando as ferramentas de app/core/ai_tools.py
#           (function calling) e lembra das últimas mensagens da conversa
#
# Se a OpenAI falhar, a resposta sai do modo local.

import json
import os

from dotenv import load_dotenv

from app.core import ai_tools
from app.core.smart_ai import SmartAI
from app.core.stock_analysis import (
    normalizar_movimentacoes,
    normalizar_produtos,
    resumo_estoque
)
from app.core.stock_assistant import responder_estoque

load_dotenv()


MODELO = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
MAX_CHAMADAS_FERRAMENTAS = 6
MENSAGENS_DE_MEMORIA = 6

INSTRUCOES = """Você é o Smart AI, assistente do Smart Stock Manager (controle de estoque).
Responda em português do Brasil, de forma direta e útil, como um analista de estoque experiente.

Regras:
- Use as ferramentas para buscar QUALQUER número. Nunca invente produtos, quantidades, valores ou datas.
- Para falar de um produto citado pelo nome, chame buscar_produtos e depois detalhes_produto com o SKU.
- Se a busca trouxer vários produtos parecidos (variações Pro/Compacto), mostre-os numa tabela curta ou pergunte qual.
- Períodos ("mês passado", "últimos 15 dias") viram datas AAAA-MM-DD a partir da data de referência.
- Formatação: **negrito**, listas com "- " e no máximo uma tabela markdown curta (até 10 linhas). Valores em R$ no padrão brasileiro.
- Termine com uma recomendação prática quando fizer sentido (o que comprar, o que conferir).
- Você não altera dados. Para gerar pedidos, diga que o botão de confirmação aparece no chat ou na tela Compras.

Regras do negócio:
- Status: Crítico quando estoque ≤ 35% do mínimo; Estoque baixo quando ≤ mínimo.
- Ponto de pedido = demanda diária (saídas dos últimos 90 dias) × prazo do fornecedor + estoque de segurança (95%).
- Sugestão de compra leva o produto ao estoque máximo.
- Curva ABC: A = até 80% do valor consumido, B = até 95%, C = restante.
- Estoque parado: com saldo e sem saída há 60 dias."""


def ia_ativa():
    return (
        os.getenv("USAR_IA", "false").lower() == "true"
        and bool(os.getenv("OPENAI_API_KEY"))
    )


def _cliente():
    from openai import OpenAI
    return OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def _texto_saida(resposta):
    texto = getattr(resposta, "output_text", None)
    if texto:
        return texto
    partes = []
    for item in getattr(resposta, "output", []) or []:
        for conteudo in getattr(item, "content", []) or []:
            if getattr(conteudo, "text", None):
                partes.append(conteudo.text)
    return "\n".join(partes)


def responder_openai(ferramentas, mensagem, historico=None, usuario=None, foco=None, cliente=None):
    """Conversa com o modelo deixando que ele chame as ferramentas. Retorna o texto."""
    cliente = cliente or _cliente()

    situacao = [f"Data de referência: {ferramentas.hoje.isoformat()}."]
    if usuario:
        situacao.append(f"Usuário: {usuario.get('nome')} (perfil {usuario.get('perfil')}).")
    if foco:
        situacao.append(f"Assunto em foco na conversa: {foco}.")

    entrada = []
    for registro in (historico or [])[-MENSAGENS_DE_MEMORIA:]:
        entrada.append({"role": "user", "content": registro["mensagem"]})
        entrada.append({"role": "assistant", "content": registro["resposta"]})
    entrada.append({"role": "user", "content": f"[{' '.join(situacao)}]\n{mensagem}"})

    for _ in range(MAX_CHAMADAS_FERRAMENTAS):
        resposta = cliente.responses.create(
            model=MODELO,
            instructions=INSTRUCOES,
            input=entrada,
            tools=ai_tools.FERRAMENTAS_OPENAI,
        )

        chamadas = [item for item in resposta.output if getattr(item, "type", "") == "function_call"]
        if not chamadas:
            return _texto_saida(resposta)

        entrada.extend(resposta.output)
        for chamada in chamadas:
            try:
                argumentos = json.loads(chamada.arguments or "{}")
            except json.JSONDecodeError:
                argumentos = {}
            resultado = ai_tools.executar(ferramentas, chamada.name, argumentos)
            entrada.append({
                "type": "function_call_output",
                "call_id": chamada.call_id,
                "output": json.dumps(resultado, ensure_ascii=False, default=str)[:24000],
            })

    raise RuntimeError("A IA fez chamadas demais sem concluir a resposta.")


def conversar(conexao, mensagem, usuario=None, contexto=None, historico=None, pagina=None, sku=None, cliente=None):
    """
    Responde uma mensagem do chat.
    Retorna {texto, sugestoes, acoes, contexto, intencao, modo}.
    """
    contexto = dict(contexto or {})

    # Na tela de um produto, ele vira o assunto padrão
    if pagina == "product" and sku and not contexto.get("skus"):
        contexto.update({"skus": [sku], "exato": True})

    motor = SmartAI(conexao, usuario)
    local = motor.responder(mensagem, contexto)
    local["modo"] = "local"

    if not ia_ativa() and cliente is None:
        return local

    foco = None
    skus = local["contexto"].get("skus") or []
    if skus and local["contexto"].get("exato"):
        produto = motor.f.por_sku.get(skus[0])
        foco = f"produto {produto['produto']} ({skus[0]})" if produto else None
    elif local["contexto"].get("fornecedor"):
        foco = f"fornecedor {local['contexto']['fornecedor']}"
    elif local["contexto"].get("categoria"):
        foco = f"categoria {local['contexto']['categoria']}"

    try:
        texto = responder_openai(motor.f, mensagem, historico, usuario, foco, cliente)
        if not texto.strip():
            raise RuntimeError("Resposta vazia.")
        # Texto do modelo; sugestões, botões e memória do motor local
        return {**local, "texto": texto, "modo": "openai"}
    except Exception as erro:
        print(f"Não foi possível usar a OpenAI ({erro}). Respondendo no modo local.")
        return local


# ---------- Compatibilidade: perguntas com dados enviados pela tela ----------

def perguntar_ia(pergunta, produtos=None, movimentacoes=None):
    """Retorna (resposta, modo) usando dados passados diretamente (sem banco)."""

    if not ia_ativa():
        return responder_estoque(pergunta, produtos, movimentacoes), "local"

    try:
        resumo = resumo_estoque(normalizar_produtos(produtos), normalizar_movimentacoes(movimentacoes))
        resposta = _cliente().responses.create(
            model=MODELO,
            instructions=INSTRUCOES,
            input=f"Dados do estoque:\n{json.dumps(resumo, ensure_ascii=False, default=str)}\n\nPergunta: {pergunta}"
        )
        return resposta.output_text, "openai"
    except Exception as erro:
        print(f"Não foi possível acessar a IA: {erro}")
        return responder_estoque(pergunta, produtos, movimentacoes), "local"
