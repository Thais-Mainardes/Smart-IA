# Testes do Smart AI 2.0: entendimento, contexto, ferramentas e modo OpenAI.

from datetime import date
from types import SimpleNamespace

import pytest

from app.core import ai_tools, nlp
from app.core.smart_ai import SmartAI, boas_vindas
from app.database import stock_db
from app.services import ai_service

HOJE = date(2026, 11, 30)
ADMIN = {"nome": "Thais Mainardes", "perfil": "admin"}
OPERADOR = {"nome": "Operador de Estoque", "perfil": "operador"}


@pytest.fixture()
def conexao(tmp_path):
    con = stock_db.conectar(tmp_path / "teste.db")
    yield con
    con.close()


@pytest.fixture()
def ia(conexao):
    return SmartAI(conexao, ADMIN, hoje=HOJE)


def conversa(ia, *perguntas):
    contexto, respostas = {}, []
    for pergunta in perguntas:
        resposta = ia.responder(pergunta, contexto)
        contexto = resposta["contexto"]
        respostas.append(resposta)
    return respostas


# ---------- Linguagem ----------

def test_encontra_produto_com_erro_de_digitacao(ia):
    skus, exato = nlp.encontrar_produtos("qnto tem do notbook pro?", ia.f.produtos)
    assert skus == ["SKU-1005"] and exato


def test_nome_generico_traz_as_variacoes(ia):
    skus, exato = nlp.encontrar_produtos("quanto tenho de mouse", ia.f.produtos)
    assert set(skus) == {"SKU-1010", "SKU-1011", "SKU-1012"} and not exato


def test_frases_sem_produto_nao_acham_produto(ia):
    for frase in ["o que preciso repor", "resumo do estoque", "estoque parado", "giro por categoria"]:
        assert nlp.encontrar_produtos(frase, ia.f.produtos)[0] == []


def test_encontra_fornecedor_e_categoria(ia):
    assert nlp.encontrar_fornecedor("telefone da megapak", ia.f.fornecedores)["id_fornecedor"] == "FOR-011"
    assert nlp.encontrar_categoria("parados de eletronicos", ia.f.categorias) == "Eletrônicos & TI"


@pytest.mark.parametrize("texto,inicio,fim", [
    ("saídas do mês passado", date(2026, 10, 1), date(2026, 10, 31)),
    ("últimos 15 dias", date(2026, 11, 16), date(2026, 11, 30)),
    ("semana passada", date(2026, 11, 23), date(2026, 11, 29)),
    ("em setembro", date(2026, 9, 1), date(2026, 9, 30)),
    ("ontem", date(2026, 11, 29), date(2026, 11, 29)),
])
def test_periodos(texto, inicio, fim):
    assert nlp.periodo(texto, HOJE)[:2] == (inicio, fim)


# ---------- Respostas ----------

@pytest.mark.parametrize("pergunta,intencao", [
    ("oi", "saudacao"),
    ("me dá um resumo do estoque", "resumo"),
    ("o que preciso repor?", "repor"),
    ("quando devo comprar?", "quando_comprar"),
    ("quando o SKU-1010 vai acabar", "ruptura"),
    ("o que mais saiu no mês passado?", "ranking"),
    ("entradas dos últimos 15 dias", "movimentacoes"),
    ("curva abc", "abc"),
    ("estoque parado", "parado"),
    ("giro por categoria", "giro"),
    ("quanto vale o estoque?", "valor"),
    ("pedidos em andamento", "pedidos"),
    ("telefone da megapack", "fornecedor"),
    ("o que é ponto de pedido?", "conceito"),
    ("saídas fora do padrão", "anomalias"),
    ("gere o pedido da nexus", "gerar_pedido"),
])
def test_intencoes(ia, pergunta, intencao):
    assert ia.responder(pergunta)["intencao"] == intencao


def test_resposta_de_produto_tem_dados_e_link(ia):
    r = ia.responder("detalhes do SKU-1005")
    assert "Notebook Corporativo i5 16GB (Pro / Reforçado)" in r["texto"]
    assert "Delta Segurança" in r["texto"]
    assert r["acoes"][0]["url"] == "product.html?code=SKU-1005"


def test_continua_o_assunto_da_conversa(ia):
    lista, variacao, fornecedor, compra = conversa(
        ia, "quanto tenho de notebook?", "e o pro?", "fornecedor dele", "quando devo comprar ele?")
    assert "3 produtos" in lista["texto"]
    assert variacao["contexto"]["skus"] == ["SKU-1005"]
    assert "Delta Segurança e EPIs" in fornecedor["texto"]
    assert "Comprar 138 UN" in compra["texto"]


def test_continuacao_troca_so_o_filtro(ia):
    _, segunda = conversa(ia, "o que mais saiu no mês passado?", "e em ferramentas?")
    assert segunda["intencao"] == "ranking"
    assert "Ferramentas & Manutenção" in segunda["texto"]


def test_pergunta_nova_nao_herda_fornecedor(ia):
    _, geral = conversa(ia, "o que comprar da nexus?", "quando devo comprar?")
    assert "26 itens" in geral["texto"]


def test_gerar_pedido_pede_confirmacao_e_respeita_perfil(conexao):
    admin = SmartAI(conexao, ADMIN, hoje=HOJE).responder("gere o pedido da nexus")
    acao = admin["acoes"][0]
    assert acao["tipo"] == "gerar_pedido" and acao["fornecedores"] == ["FOR-014"] and acao["confirmar"]

    operador = SmartAI(conexao, OPERADOR, hoje=HOJE).responder("gere o pedido da nexus")
    assert "administradores" in operador["texto"]
    assert not any(a["tipo"] == "gerar_pedido" for a in operador["acoes"])


def test_nao_entendi_sugere_caminhos(ia):
    r = ia.responder("asdf qwerty")
    assert r["intencao"] is None and "Ajuda" in r["sugestoes"]


def test_boas_vindas_na_tela_do_produto(conexao):
    r = boas_vindas(conexao, ADMIN, pagina="product", sku="SKU-1010")
    assert "Mouse Óptico Ergonômico" in r["texto"]
    assert r["contexto"]["skus"] == ["SKU-1010"]


# ---------- Ferramentas ----------

def test_ferramenta_inexistente_ou_privada(conexao):
    f = ai_tools.Ferramentas(conexao, HOJE)
    assert "erro" in ai_tools.executar(f, "apagar_tudo", {})
    assert "erro" in ai_tools.executar(f, "_filtrar", {})


def test_movimentacoes_compara_com_periodo_anterior(conexao):
    f = ai_tools.Ferramentas(conexao, HOJE)
    r = ai_tools.executar(f, "movimentacoes_periodo", {"inicio": "2026-10-01", "fim": "2026-10-31"})
    assert r["saidas"] > 0 and r["periodo_anterior"]["inicio"] == "2026-08-31"


def test_todas_as_ferramentas_da_openai_existem(conexao):
    f = ai_tools.Ferramentas(conexao, HOJE)
    for ferramenta in ai_tools.FERRAMENTAS_OPENAI:
        assert callable(getattr(f, ferramenta["name"]))


# ---------- Modo OpenAI (cliente simulado) ----------

class ClienteFalso:
    """Primeiro pede uma ferramenta; depois responde com o resultado."""

    def __init__(self):
        self.entradas = []
        self.responses = self

    def create(self, **kwargs):
        self.entradas.append(kwargs["input"])
        if len(self.entradas) == 1:
            chamada = SimpleNamespace(type="function_call", name="detalhes_produto",
                                      arguments='{"sku": "SKU-1005"}', call_id="c1")
            return SimpleNamespace(output=[chamada], output_text="")
        saida = kwargs["input"][-1]
        assert saida["type"] == "function_call_output" and "SKU-1005" in saida["output"]
        return SimpleNamespace(output=[], output_text="O notebook Pro tem **12 UN**.")


def test_modo_openai_usa_ferramentas_e_memoria(conexao):
    cliente = ClienteFalso()
    historico = [{"mensagem": "oi", "resposta": "Olá!"}]
    r = ai_service.conversar(conexao, "e o notebook pro?", ADMIN, historico=historico, cliente=cliente)

    assert r["modo"] == "openai" and "12 UN" in r["texto"]
    assert cliente.entradas[0][0] == {"role": "user", "content": "oi"}
    assert r["contexto"]["skus"] == ["SKU-1005"]


def test_modo_openai_com_erro_volta_para_o_local(conexao):
    class Quebrado:
        responses = SimpleNamespace(create=lambda **_: (_ for _ in ()).throw(RuntimeError("sem internet")))

    r = ai_service.conversar(conexao, "resumo do estoque", ADMIN, cliente=Quebrado())
    assert r["modo"] == "local" and "Visão geral" in r["texto"]
