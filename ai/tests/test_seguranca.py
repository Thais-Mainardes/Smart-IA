# Segurança, auditoria, LGPD e administração.

import json

import pytest

import server
from app.database import stock_db
from app.services import email as email_service

SENHA_NOVA = "Estoque2026"


@pytest.fixture
def app_seguro(tmp_path, monkeypatch):
    """Banco novo com a regra de produção: troca de senha obrigatória no primeiro acesso."""
    monkeypatch.setenv("USAR_IA", "false")
    monkeypatch.setenv("SECRET_KEY", "chave-de-teste-com-mais-de-32-caracteres")
    monkeypatch.setenv("EXIGIR_TROCA_SENHA_INICIAL", "true")
    server.app.config["TESTING"] = True
    server.app.config["TESTAR_LIMITE"] = False
    server.app.config["DB_PATH"] = stock_db.criar_banco(tmp_path / "seguro.db")
    email_service.ENVIADOS.clear()
    return server.app


def entrar(app, email="admin@smartstock.com", senha="123456"):
    resposta = app.test_client().post("/api/login", json={"email": email, "senha": senha})
    return resposta


def cliente_com(app, token):
    cliente = app.test_client()
    cliente.environ_base["HTTP_AUTHORIZATION"] = f"Bearer {token}"
    return cliente


def admin_pronto(app):
    """Admin que já trocou a senha inicial."""
    token = entrar(app).get_json()["token"]
    troca = cliente_com(app, token).post("/api/me/senha", json={"senha_atual": "123456", "nova_senha": SENHA_NOVA})
    return cliente_com(app, troca.get_json()["token"])


# ---------- Senha ----------

def test_primeiro_acesso_exige_trocar_a_senha(app_seguro):
    login = entrar(app_seguro).get_json()
    assert login["usuario"]["deve_trocar_senha"] is True
    cliente = cliente_com(app_seguro, login["token"])

    bloqueado = cliente.get("/api/produtos")
    assert bloqueado.status_code == 403 and bloqueado.get_json()["trocar_senha"] is True
    assert cliente.get("/api/me").status_code == 200

    troca = cliente.post("/api/me/senha", json={"senha_atual": "123456", "nova_senha": SENHA_NOVA})
    assert troca.status_code == 200
    novo = cliente_com(app_seguro, troca.get_json()["token"])
    assert novo.get("/api/produtos").status_code == 200

    # O token antigo deixou de valer
    assert cliente.get("/api/me").status_code == 401


@pytest.mark.parametrize("senha,mensagem", [
    ("curta1", "pelo menos 8"),
    ("somenteletras", "letras e números"),
    ("12345678", "letras e números"),
    ("senha123", "muito comum"),
    ("admin2026x", "nome ou e-mail"),
])
def test_politica_de_senha(app_seguro, senha, mensagem):
    token = entrar(app_seguro).get_json()["token"]
    resposta = cliente_com(app_seguro, token).post("/api/me/senha", json={"senha_atual": "123456", "nova_senha": senha})
    assert resposta.status_code == 400 and mensagem in resposta.get_json()["erro"]


def test_bloqueio_apos_cinco_tentativas(app_seguro):
    for _ in range(4):
        assert entrar(app_seguro, senha="errada").status_code == 401
    quinta = entrar(app_seguro, senha="errada")
    assert quinta.status_code == 423

    # Mesmo com a senha certa, continua bloqueado
    certa = entrar(app_seguro)
    assert certa.status_code == 423 and "bloqueado" in certa.get_json()["erro"]


def test_esqueci_minha_senha_por_email(app_seguro):
    anonimo = app_seguro.test_client()
    resposta = anonimo.post("/api/senha/esqueci", json={"email": "operador@smartstock.com"})
    desconhecido = anonimo.post("/api/senha/esqueci", json={"email": "ninguem@empresa.com"})
    # Mesma resposta para e-mail cadastrado ou não
    assert resposta.get_json() == desconhecido.get_json()
    assert len(email_service.ENVIADOS) == 1

    texto = email_service.ENVIADOS[0]["texto"]
    token = texto.split("redefinir=")[1].split()[0]
    redefinida = anonimo.post("/api/senha/redefinir", json={"token": token, "nova_senha": SENHA_NOVA})
    assert redefinida.status_code == 200
    assert entrar(app_seguro, "operador@smartstock.com", SENHA_NOVA).status_code == 200

    # O link só vale uma vez
    de_novo = anonimo.post("/api/senha/redefinir", json={"token": token, "nova_senha": "OutraSenha99"})
    assert de_novo.status_code == 400


def test_link_de_redefinicao_nao_serve_como_login(app_seguro):
    app_seguro.test_client().post("/api/senha/esqueci", json={"email": "admin@smartstock.com"})
    token = email_service.ENVIADOS[0]["texto"].split("redefinir=")[1].split()[0]
    assert cliente_com(app_seguro, token).get("/api/me").status_code == 401


def test_limite_de_tentativas_por_ip(app_seguro):
    app_seguro.config["TESTAR_LIMITE"] = True
    try:
        codigos = [app_seguro.test_client().post("/api/senha/esqueci", json={"email": "x@y.com"}).status_code for _ in range(7)]
    finally:
        app_seguro.config["TESTAR_LIMITE"] = False
        server._tentativas_ip.clear()
    assert codigos[:5] == [200] * 5 and codigos[5] == 429


# ---------- Administração de usuários ----------

def test_desativar_usuario_derruba_a_sessao(app_seguro):
    admin = admin_pronto(app_seguro)
    usuarios = admin.get("/api/usuarios").get_json()
    operador_id = next(u["id"] for u in usuarios if u["perfil"] == "operador")

    token_operador = entrar(app_seguro, "operador@smartstock.com").get_json()["token"]
    resposta = admin.put(f"/api/usuarios/{operador_id}", json={"ativo": False})
    assert resposta.status_code == 200 and resposta.get_json()["ativo"] is False

    assert cliente_com(app_seguro, token_operador).get("/api/me").status_code == 401
    assert entrar(app_seguro, "operador@smartstock.com").status_code == 401


def test_admin_nao_se_desativa_e_sempre_sobra_um_admin(app_seguro):
    admin = admin_pronto(app_seguro)
    meu_id = admin.get("/api/me").get_json()["id"]
    assert admin.put(f"/api/usuarios/{meu_id}", json={"ativo": False}).status_code == 409
    assert admin.put(f"/api/usuarios/{meu_id}", json={"perfil": "operador"}).status_code == 409


def test_senha_temporaria_exige_troca(app_seguro):
    admin = admin_pronto(app_seguro)
    operador_id = next(u["id"] for u in admin.get("/api/usuarios").get_json() if u["perfil"] == "operador")
    temporaria = admin.post(f"/api/usuarios/{operador_id}/redefinir-senha").get_json()["senha_temporaria"]

    login = entrar(app_seguro, "operador@smartstock.com", temporaria).get_json()
    assert login["usuario"]["deve_trocar_senha"] is True


def test_operador_nao_administra_usuarios(app_seguro):
    admin_pronto(app_seguro)
    token = entrar(app_seguro, "operador@smartstock.com").get_json()["token"]
    troca = cliente_com(app_seguro, token).post("/api/me/senha", json={"senha_atual": "123456", "nova_senha": SENHA_NOVA})
    operador = cliente_com(app_seguro, troca.get_json()["token"])
    assert operador.get("/api/usuarios").status_code == 403
    assert operador.get("/api/auditoria").status_code == 403


# ---------- Auditoria ----------

def test_auditoria_registra_antes_e_depois(app_seguro):
    admin = admin_pronto(app_seguro)
    produto = admin.get("/api/produtos/SKU-1001").get_json()
    admin.put("/api/produtos/SKU-1001", json={**produto, "custo_unitario_brl": 700, "estoque_atual": produto["estoque_atual"]})
    admin.post("/api/movimentacoes", json={"sku": "SKU-1001", "tipo_movimentacao": "Saída (Venda)", "quantidade": 2})

    eventos = admin.get("/api/auditoria?entidade=produto&chave=SKU-1001").get_json()
    edicao = eventos["itens"][0]
    assert edicao["acao"] == "editar" and edicao["usuario"] == "Administrador"
    assert edicao["antes"]["custo_unitario_brl"] == 680
    assert edicao["depois"]["custo_unitario_brl"] == 700

    acessos = admin.get("/api/auditoria?entidade=acesso").get_json()
    assert {"login"} <= {e["acao"] for e in acessos["itens"]}
    movimento = admin.get("/api/auditoria?entidade=movimentacao").get_json()["itens"][0]
    assert movimento["depois"]["quantidade"] == -2

    csv = admin.get("/api/auditoria/exportar.csv")
    assert csv.status_code == 200 and "Data/hora;Usuário" in csv.get_data(as_text=True)


def test_auditoria_nao_guarda_senha(app_seguro):
    admin = admin_pronto(app_seguro)
    admin.post("/api/usuarios", json={"nome": "Maria", "email": "maria@empresa.com", "senha": "Maria2026x", "perfil": "operador"})
    texto = json.dumps(admin.get("/api/auditoria?entidade=usuario").get_json())
    assert "Maria2026x" not in texto


# ---------- Conversas e LGPD ----------

def test_conversa_e_so_de_quem_criou(app_seguro):
    admin = admin_pronto(app_seguro)
    conversa_id = admin.post("/api/chat", json={"mensagem": "resumo do estoque"}).get_json()["conversa_id"]

    token = entrar(app_seguro, "operador@smartstock.com").get_json()["token"]
    troca = cliente_com(app_seguro, token).post("/api/me/senha", json={"senha_atual": "123456", "nova_senha": SENHA_NOVA})
    operador = cliente_com(app_seguro, troca.get_json()["token"])

    assert operador.get(f"/api/conversas/{conversa_id}").status_code == 404
    assert operador.delete(f"/api/conversas/{conversa_id}").status_code == 404
    assert operador.get("/api/conversas").get_json() == []
    # Mandar o id de outra pessoa no chat cria uma conversa nova, sem vazar a outra
    nova = operador.post("/api/chat", json={"mensagem": "oi", "conversa_id": conversa_id}).get_json()
    assert nova["conversa_id"] != conversa_id


def test_exportar_meus_dados(app_seguro):
    admin = admin_pronto(app_seguro)
    admin.post("/api/chat", json={"mensagem": "oi"})
    resposta = admin.get("/api/me/dados")
    assert "attachment" in resposta.headers["Content-Disposition"]
    dados = json.loads(resposta.get_data(as_text=True))
    assert dados["usuario"]["email"] == "admin@smartstock.com"
    assert len(dados["conversas_ia"]) == 1 and dados["auditoria"]


def test_anonimizar_ex_colaborador(app_seguro):
    admin = admin_pronto(app_seguro)
    operador_id = next(u["id"] for u in admin.get("/api/usuarios").get_json() if u["perfil"] == "operador")
    anonimo = admin.post(f"/api/usuarios/{operador_id}/anonimizar").get_json()
    assert anonimo["email"].endswith("@anonimo.invalid") and anonimo["ativo"] is False


# ---------- Infraestrutura ----------

def test_cabecalhos_de_seguranca(app_seguro):
    resposta = app_seguro.test_client().get("/api/status")
    assert resposta.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'self'" in resposta.headers["Content-Security-Policy"]
    assert resposta.headers["X-Content-Type-Options"] == "nosniff"


def test_backup_pelo_painel(app_seguro, tmp_path, monkeypatch):
    if str(server.app.config["DB_PATH"]).startswith("postgres"):
        pytest.skip("backup do PostgreSQL usa pg_dump")
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path / "backups"))
    admin = admin_pronto(app_seguro)
    criado = admin.post("/api/admin/backups")
    assert criado.status_code == 201 and criado.get_json()["arquivo"].endswith(".db")
    assert len(admin.get("/api/admin/backups").get_json()["backups"]) == 1


def test_documentacao_da_api(app_seguro):
    cliente = app_seguro.test_client()
    spec = cliente.get("/api/openapi.json").get_json()
    assert spec["openapi"].startswith("3.")
    assert "/api/produtos/{sku}" in spec["paths"] and "put" in spec["paths"]["/api/produtos/{sku}"]
    assert spec["paths"]["/api/login"]["post"]["security"] == []
    assert spec["paths"]["/api/auditoria"]["get"]["summary"].startswith("Trilha de auditoria")
    assert "swagger-ui" in cliente.get("/api/docs").get_data(as_text=True)


def test_metricas_prometheus(app_seguro):
    admin = admin_pronto(app_seguro)
    admin.get("/api/produtos")
    texto = app_seguro.test_client().get("/metrics").get_data(as_text=True)
    assert 'smartstock_http_requisicoes_total{metodo="GET",rota="/api/produtos",status="200"}' in texto
    assert "smartstock_produtos 150" in texto
    assert "smartstock_http_duracao_segundos_bucket" in texto
    assert "smartstock_logins_recusados_24h" in texto


def test_metricas_com_token(app_seguro, monkeypatch):
    monkeypatch.setenv("METRICS_TOKEN", "segredo-das-metricas")
    cliente = app_seguro.test_client()
    assert cliente.get("/metrics").status_code == 401
    assert cliente.get("/metrics", headers={"Authorization": "Bearer segredo-das-metricas"}).status_code == 200
