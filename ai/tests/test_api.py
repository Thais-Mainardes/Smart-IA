import pytest

from app.database import stock_db
import server


def _logar(cliente, email="admin@smartstock.com", senha="123456"):
    resposta = cliente.post("/api/login", json={"email": email, "senha": senha})
    cliente.environ_base["HTTP_AUTHORIZATION"] = f"Bearer {resposta.get_json()['token']}"
    return cliente


@pytest.fixture
def app_teste(tmp_path, monkeypatch):
    monkeypatch.setenv("EXIGIR_TROCA_SENHA_INICIAL", "false")
    monkeypatch.setenv("USAR_IA", "false")
    monkeypatch.setenv("SECRET_KEY", "chave-de-teste-com-mais-de-32-caracteres")
    server.app.config["TESTING"] = True
    server.app.config["DB_PATH"] = stock_db.criar_banco(tmp_path / "teste.db")
    return server.app


@pytest.fixture
def cliente(app_teste):
    return _logar(app_teste.test_client())


@pytest.fixture
def operador(app_teste):
    return _logar(app_teste.test_client(), "operador@smartstock.com")


@pytest.fixture
def anonimo(app_teste):
    return app_teste.test_client()


CONTEXTO = {
    "produtos": [
        {"code": "P002", "name": "Mouse", "category": "Periféricos", "stock": 3, "minimumStock": 5}
    ],
    "movimentacoes": []
}


def test_status(cliente):
    resposta = cliente.get("/api/status")

    assert resposta.status_code == 200
    dados = resposta.get_json()
    assert dados["banco"] in ("sqlite", "postgresql")
    assert {**dados, "banco": "-"} == {"online": True, "modo": "local", "banco": "-", "demo": False}


def test_chat_responde_e_salva_conversa(cliente):
    resposta = cliente.post("/api/chat", json={"mensagem": "o que repor?", "contexto": CONTEXTO})
    dados = resposta.get_json()

    assert resposta.status_code == 200
    assert "Mouse" in dados["resposta"]
    assert dados["modo"] == "local"

    conversa = cliente.get(f"/api/conversas/{dados['conversa_id']}").get_json()
    assert conversa["mensagens"][0]["mensagem"] == "o que repor?"


def test_chat_continua_a_mesma_conversa(cliente):
    primeira = cliente.post("/api/chat", json={"mensagem": "oi"}).get_json()
    cliente.post("/api/chat", json={"mensagem": "obrigada", "conversa_id": primeira["conversa_id"]})

    lista = cliente.get("/api/conversas").get_json()

    assert len(lista) == 1
    assert lista[0]["total_mensagens"] == 2


def test_chat_rejeita_mensagem_vazia(cliente):
    assert cliente.post("/api/chat", json={"mensagem": "  "}).status_code == 400


def test_chat_rejeita_mensagem_longa(cliente):
    assert cliente.post("/api/chat", json={"mensagem": "a" * 1001}).status_code == 400


def test_insights(cliente):
    dados = cliente.post("/api/insights", json=CONTEXTO).get_json()

    assert dados["insights"][0]["titulo"] == "Reposição urgente"


def test_excluir_conversa(cliente):
    conversa_id = cliente.post("/api/chat", json={"mensagem": "oi"}).get_json()["conversa_id"]

    assert cliente.delete(f"/api/conversas/{conversa_id}").status_code == 200
    assert cliente.get(f"/api/conversas/{conversa_id}").status_code == 404


def test_cors_para_live_server(cliente):
    resposta = cliente.get("/api/status", headers={"Origin": "http://127.0.0.1:5500"})

    assert resposta.headers["Access-Control-Allow-Origin"] == "http://127.0.0.1:5500"


def test_cors_bloqueia_outras_origens(cliente):
    resposta = cliente.get("/api/status", headers={"Origin": "https://site-estranho.com"})

    assert "Access-Control-Allow-Origin" not in resposta.headers


def test_serve_o_front_end(anonimo):
    cliente = anonimo
    assert b"Smart Stock" in cliente.get("/").data
    assert cliente.get("/index.html").status_code == 200


def test_dados_completos(cliente):
    dados = cliente.get("/api/dados").get_json()

    assert len(dados["produtos"]) == 150
    assert len(dados["movimentacoes"]) == 1000
    assert len(dados["fornecedores"]) == 15
    assert dados["kpis"]["total_skus"] == 150


def test_chat_usa_o_banco_quando_nao_recebe_contexto(cliente):
    dados = cliente.post("/api/chat", json={"mensagem": "o que preciso repor?"}).get_json()

    assert "críticos" in dados["resposta"]
    assert dados["sugestoes"] and dados["acoes"]


def test_movimentacao_pela_api(cliente):
    resposta = cliente.post("/api/movimentacoes", json={
        "sku": "SKU-1001", "tipo_movimentacao": "Saída (Venda)", "quantidade": 2
    })

    assert resposta.status_code == 201
    assert cliente.get("/api/produtos/SKU-1001").get_json()["estoque_atual"] == 78


def test_erro_de_negocio_vira_resposta_clara(cliente):
    resposta = cliente.post("/api/movimentacoes", json={
        "sku": "SKU-1010", "tipo_movimentacao": "Saída (Venda)", "quantidade": 50
    })

    assert resposta.status_code == 400
    assert "Estoque insuficiente" in resposta.get_json()["erro"]


def test_produto_inexistente(cliente):
    assert cliente.get("/api/produtos/SKU-0000").status_code == 404


def test_excluir_produto_com_historico_retorna_409(cliente):
    assert cliente.delete("/api/produtos/SKU-1001").status_code == 409


# ---------- Login e perfis ----------

def test_sem_login_a_api_recusa(anonimo):
    assert anonimo.get("/api/dados").status_code == 401
    assert anonimo.get("/api/status").status_code == 200


def test_login_com_senha_errada(anonimo):
    resposta = anonimo.post("/api/login", json={"email": "admin@smartstock.com", "senha": "errada"})
    assert resposta.status_code == 401


def test_token_invalido(anonimo):
    anonimo.environ_base["HTTP_AUTHORIZATION"] = "Bearer abc.def"
    assert anonimo.get("/api/me").status_code == 401


def test_me_mostra_o_perfil(operador):
    assert operador.get("/api/me").get_json()["perfil"] == "operador"


def test_operador_nao_cadastra_produto(operador):
    assert operador.post("/api/produtos", json={}).status_code == 403


def test_operador_registra_movimentacao_com_seu_nome(operador):
    mov = operador.post("/api/movimentacoes", json={
        "sku": "SKU-1001", "tipo_movimentacao": "Saída (Venda)", "quantidade": 1, "responsavel": "Outra pessoa"
    }).get_json()
    assert mov["responsavel"] == "Operador de Estoque"


def test_admin_cria_usuario_e_ele_entra(cliente, app_teste):
    novo = cliente.post("/api/usuarios", json={
        "nome": "Thais", "email": "thais@smartstock.com", "senha": "Segredo2026", "perfil": "operador"
    })
    assert novo.status_code == 201
    assert app_teste.test_client().post("/api/login", json={
        "email": "THAIS@smartstock.com", "senha": "Segredo2026"
    }).status_code == 200


def test_trocar_senha(cliente):
    assert cliente.post("/api/me/senha", json={"senha_atual": "x", "nova_senha": "NovaSenha2026"}).status_code == 403
    assert cliente.post("/api/me/senha", json={"senha_atual": "123456", "nova_senha": "nova123"}).status_code == 400
    assert cliente.post("/api/me/senha", json={"senha_atual": "123456", "nova_senha": "NovaSenha2026"}).status_code == 200


# ---------- Previsão, compras e relatórios ----------

def test_previsao(cliente):
    dados = cliente.get("/api/previsao").get_json()
    assert len(dados["itens"]) == 150
    assert dados["resumo"]["itens_a_comprar"] > 0
    assert {"ponto_pedido", "comprar_ate", "quantidade_sugerida"} <= set(dados["itens"][0])


def test_ciclo_do_pedido(cliente, operador):
    sugestoes = cliente.get("/api/pedidos/sugestoes").get_json()
    assert sugestoes

    criados = cliente.post("/api/pedidos/gerar", json={"fornecedores": [sugestoes[0]["id_fornecedor"]]}).get_json()
    assert len(criados) == 1
    pedido = criados[0]
    item = pedido["itens"][0]

    assert operador.post(f"/api/pedidos/{pedido['id_pedido']}/enviar").status_code == 403
    assert cliente.post(f"/api/pedidos/{pedido['id_pedido']}/enviar").get_json()["status"] == "Enviado"

    recebido = operador.post(f"/api/pedidos/{pedido['id_pedido']}/receber").get_json()
    assert recebido["status"] == "Recebido"
    assert recebido["recebido_por"] == "Operador de Estoque"

    produto = cliente.get(f"/api/produtos/{item['sku']}").get_json()
    assert produto["estoque_atual"] == item["estoque_atual"] + item["quantidade"]
    assert produto["movimentacoes"][0]["documento_ref"] == pedido["id_pedido"]

    assert cliente.post(f"/api/pedidos/{pedido['id_pedido']}/receber").status_code == 409


def test_pedido_nao_repete_item_ja_pedido(cliente):
    antes = sum(len(g["itens"]) for g in cliente.get("/api/pedidos/sugestoes").get_json())
    cliente.post("/api/pedidos/gerar", json={})
    assert cliente.get("/api/pedidos/sugestoes").get_json() == []
    assert antes > 0


def test_exportar_pedido(cliente):
    pedido = cliente.post("/api/pedidos", json={
        "id_fornecedor": "FOR-001", "itens": [{"sku": "SKU-1001", "quantidade": 3}]
    }).get_json()

    pdf = cliente.get(f"/api/pedidos/{pedido['id_pedido']}/pdf")
    xlsx = cliente.get(f"/api/pedidos/{pedido['id_pedido']}/xlsx")

    assert pdf.data[:4] == b"%PDF"
    assert xlsx.data[:2] == b"PK"
    assert pedido["total_brl"] == 3 * 680.0


def test_relatorios(cliente):
    dados = cliente.get("/api/relatorios").get_json()
    assert round(sum(c["percentual_valor"] for c in dados["abc"]["resumo"].values())) == 100
    assert cliente.get("/api/relatorios/exportar.xlsx").data[:2] == b"PK"
    assert cliente.get("/api/relatorios/exportar.pdf").data[:4] == b"%PDF"


def test_chat_responde_ponto_de_pedido(cliente):
    resposta = cliente.post("/api/chat", json={"mensagem": "quando comprar?"}).get_json()["resposta"]
    assert "ponto de pedido" in resposta


def test_chat_lembra_o_assunto_entre_mensagens(cliente):
    primeira = cliente.post("/api/chat", json={"mensagem": "detalhes do SKU-1010"}).get_json()
    segunda = cliente.post("/api/chat", json={"mensagem": "histórico dele", "conversa_id": primeira["conversa_id"]}).get_json()
    assert "Mouse Óptico Ergonômico" in segunda["resposta"]
    salvo = cliente.get(f"/api/conversas/{primeira['conversa_id']}").get_json()
    assert salvo["mensagens"][-1]["sugestoes"]


def test_chat_usa_o_produto_da_tela(cliente):
    dados = cliente.post("/api/chat", json={"mensagem": "quando devo comprar ele?", "pagina": "product", "sku": "SKU-1005"}).get_json()
    assert "Notebook Corporativo i5 16GB (Pro / Reforçado)" in dados["resposta"]


def test_boas_vindas_do_assistente(cliente):
    dados = cliente.get("/api/assistente/boas-vindas?pagina=compras").get_json()
    assert "Smart AI" in dados["texto"] and "Pedidos em andamento" in dados["sugestoes"]


def test_login_devolve_jwt_que_os_outros_servicos_entendem(app_teste):
    import jwt
    token = app_teste.test_client().post("/api/login", json={"email": "operador@smartstock.com", "senha": "123456"}).get_json()["token"]
    dados = jwt.decode(token, "chave-de-teste-com-mais-de-32-caracteres", algorithms=["HS256"], issuer="smart-stock")
    assert dados["perfil"] == "operador" and dados["nome"] == "Operador de Estoque" and dados["sub"] == "2"
