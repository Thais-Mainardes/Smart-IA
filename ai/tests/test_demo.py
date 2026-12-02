# Modo demonstração (MODO_DEMO=true): contas protegidas e banco que volta ao original.

from datetime import date, timedelta

import pytest

from app.services import demo
from tests.test_api import app_teste, cliente  # noqa: F401  (fixtures)


@pytest.fixture
def em_demo(monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "true")
    monkeypatch.setattr(demo, "_ultimo_reset", date.today())   # não recria no meio do teste
    yield


def test_status_informa_a_demo(cliente, em_demo):
    status = cliente.get("/api/status").get_json()
    assert status["demo"] is True
    assert status["demonstracao"]["contas"][0]["email"] == "admin@smartstock.com"


def test_acoes_sensiveis_ficam_bloqueadas(cliente, em_demo):
    assert cliente.post("/api/me/senha", json={"senha_atual": "123456", "nova_senha": "OutraSenha99"}).status_code == 403
    assert cliente.post("/api/usuarios", json={"nome": "X", "email": "x@x.com", "senha": "Abcdef12"}).status_code == 403
    assert cliente.put("/api/usuarios/1", json={"ativo": False}).status_code == 403
    assert cliente.post("/api/usuarios/2/anonimizar").status_code == 403
    assert cliente.post("/api/admin/backups").status_code == 403
    assert cliente.post("/api/senha/esqueci", json={"email": "admin@smartstock.com"}).status_code == 403
    # O resto do sistema funciona normalmente
    assert cliente.post("/api/pedidos/gerar", json={"fornecedores": ["FOR-014"]}).status_code in (200, 201)


def test_conta_publica_nao_e_bloqueada(cliente, em_demo):
    for _ in range(8):
        resposta = cliente.post("/api/login", json={"email": "operador@smartstock.com", "senha": "errada"})
        assert resposta.status_code == 401
    assert cliente.post("/api/login", json={"email": "operador@smartstock.com", "senha": "123456"}).status_code == 200


def test_banco_volta_ao_original_quando_o_dia_muda(cliente, monkeypatch):
    monkeypatch.setenv("MODO_DEMO", "true")
    monkeypatch.setattr(demo, "_ultimo_reset", date.today())
    resposta = cliente.post("/api/movimentacoes", json={"sku": "SKU-1001", "tipo_movimentacao": "Saída (Venda)", "quantidade": 2})
    assert resposta.status_code == 201
    assert cliente.get("/api/produtos/SKU-1001").get_json()["estoque_atual"] == 78

    monkeypatch.setattr(demo, "_ultimo_reset", date.today() - timedelta(days=1))
    assert cliente.get("/api/status").status_code == 200
    assert demo._ultimo_reset == date.today()
    original = cliente.get("/api/produtos/SKU-1001").get_json()["estoque_atual"]
    assert original == 80
