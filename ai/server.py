# ==========================================
# SMART STOCK MANAGER
# API (banco de dados, previsão, compras, relatórios, Smart AI)
# e servidor do front-end
# ==========================================
#
# Rodar:   python server.py            (dentro da pasta ai/)
# Abrir:   http://127.0.0.1:5000        → o sistema completo
# Recriar o banco a partir do .sql:    python server.py --reset-db
# Atualizar a cópia usada sem servidor: python server.py --exportar-copia
#
# O front-end também pode continuar no Live Server (porta 5500):
# a API libera o acesso (CORS) para essas origens locais.

import json
import os
import sys
import threading
import time
from collections import defaultdict, deque
from functools import wraps
from pathlib import Path

from flask import Flask, Response, g, jsonify, request, send_from_directory

from app.core import forecast, reports
from app.core.auth import PERFIS, gerar_token, gerar_token_redefinicao, ler_token_redefinicao, requer_login
from app.services import email as email_service
from app.core.stock_analysis import gerar_insights, normalizar_movimentacoes, normalizar_produtos
from app.database import conexao as conexao_db
from app.database import extras, orders, stock_db
from app.database import auditoria, backup, conversas, imagens
from app.core import central
from app.services import planilhas, demo
from app.database.sessao import banco, fechar_banco
from app.services import exports
from app.core.smart_ai import boas_vindas
from app.services.ai_service import conversar, ia_ativa, perguntar_ia


PASTA_FRONTEND = Path(__file__).resolve().parent.parent / "Frontend"

ORIGENS_PERMITIDAS = {
    origem.strip()
    for origem in os.getenv(
        "ORIGENS_PERMITIDAS",
        "http://127.0.0.1:5500,http://localhost:5500,http://127.0.0.1:5000,http://localhost:5000,null"
    ).split(",")
}

LIMITE_MENSAGEM = 1000

app = Flask(__name__, static_folder=None)
# Banco: DATABASE_URL (PostgreSQL) ou DB_PATH (arquivo SQLite, padrão ai/data/smart_stock.db)
app.config["DB_PATH"] = os.getenv("DATABASE_URL") or Path(os.getenv("DB_PATH", stock_db.ARQUIVO_DB))
app.teardown_appcontext(fechar_banco)

# Métricas (/metrics), id de requisição, logs e documentação (/api/docs)
from app.observabilidade import metricas as _metricas, openapi as _openapi  # noqa: E402
_metricas.instalar(app, banco)
_openapi.instalar(app)


# ==========================================
# INFRAESTRUTURA
# ==========================================

@app.after_request
def cabecalhos(resposta):
    origem = request.headers.get("Origin")

    if origem in ORIGENS_PERMITIDAS:
        resposta.headers["Access-Control-Allow-Origin"] = origem
        resposta.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        resposta.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
        resposta.headers["Access-Control-Expose-Headers"] = "Content-Disposition"
        resposta.headers["Vary"] = "Origin"

    # Cabeçalhos de segurança
    cabecalho = resposta.headers
    cabecalho.setdefault("X-Content-Type-Options", "nosniff")
    cabecalho.setdefault("X-Frame-Options", "DENY")
    cabecalho.setdefault("Referrer-Policy", "same-origin")
    cabecalho.setdefault("Permissions-Policy", "camera=(self), microphone=(self), geolocation=()")
    cabecalho.setdefault("Content-Security-Policy", CSP)
    if request.headers.get("X-Forwarded-Proto", request.scheme) == "https":
        cabecalho.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    if request.path.startswith("/api/"):
        cabecalho.setdefault("Cache-Control", "no-store")
    return resposta


CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self' https://cdn.jsdelivr.net",
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net",
    "img-src 'self' data: blob:",
    "font-src 'self' data: https://cdn.jsdelivr.net",
    "connect-src 'self'",
    "frame-ancestors 'none'",
    "base-uri 'self'",
    "form-action 'self'",
])


# Limite de tentativas por IP (login, esqueci a senha): protege contra robôs de força bruta
_tentativas_ip = defaultdict(deque)
_trava_tentativas = threading.Lock()


def limitar(nome, maximo, janela_segundos):
    def decorador(funcao):
        @wraps(funcao)
        def interna(*args, **kwargs):
            if not app.config.get("TESTING") or app.config.get("TESTAR_LIMITE"):
                ip = request.headers.get("X-Forwarded-For", request.remote_addr or "").split(",")[0].strip()
                agora = time.monotonic()
                with _trava_tentativas:
                    fila = _tentativas_ip[(nome, ip)]
                    while fila and agora - fila[0] > janela_segundos:
                        fila.popleft()
                    if len(fila) >= maximo:
                        espera = int(janela_segundos - (agora - fila[0])) + 1
                        return jsonify({"erro": f"Muitas tentativas. Aguarde {espera} segundos."}), 429
                    fila.append(agora)
            return funcao(*args, **kwargs)
        return interna
    return decorador


@app.errorhandler(stock_db.ErroDeNegocio)
def erro_de_negocio(erro):
    return jsonify({"erro": str(erro)}), erro.status


def _corpo():
    dados = request.get_json(silent=True)
    return dados if isinstance(dados, dict) else {}


def _erro(mensagem, status=400):
    return jsonify({"erro": mensagem}), status


def _arquivo(conteudo, nome, tipo):
    return Response(conteudo, mimetype=tipo, headers={
        "Content-Disposition": f'attachment; filename="{nome}"'
    })


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


# ==========================================
# STATUS E LOGIN
# ==========================================

@app.get("/api/status")
def status():
    resposta = {
        "online": True,
        "modo": "openai" if ia_ativa() else "local",
        "banco": "postgresql" if conexao_db.eh_postgres(app.config["DB_PATH"]) else "sqlite",
        "demo": demo.ativo()
    }
    if demo.ativo():
        resposta["demonstracao"] = demo.info()
    return jsonify(resposta)


def _usuario_resposta(usuario):
    return {**usuario, "perfil_nome": PERFIS[usuario["perfil"]]}


@app.post("/api/login")
@limitar("login", 20, 60)
def login():
    """Entrar: devolve o JWT (8–12h) e os dados do usuário."""
    dados = _corpo()
    usuario = extras.autenticar(banco(), dados.get("email"), dados.get("senha"))
    return jsonify({"token": gerar_token(usuario), "usuario": _usuario_resposta(usuario)})


@app.post("/api/logout")
@requer_login(permitir_troca_pendente=True)
def logout():
    """Sair (registra na auditoria; o token some do navegador)."""
    conexao = banco()
    with conexao:
        auditoria.registrar(conexao, "logout", "acesso", g.usuario["email"])
    return jsonify({"saiu": True})


@app.get("/api/me")
@requer_login(permitir_troca_pendente=True)
def eu():
    """Usuário logado."""
    return jsonify(_usuario_resposta(g.usuario))


@app.post("/api/me/senha")
@requer_login(permitir_troca_pendente=True)
def trocar_senha():
    """Trocar a própria senha. Devolve um token novo (os outros dispositivos saem)."""
    dados = _corpo()
    usuario = extras.trocar_senha(banco(), g.usuario["id"], dados.get("senha_atual"), dados.get("nova_senha"))
    return jsonify({"alterada": True, "token": gerar_token(usuario), "usuario": _usuario_resposta(usuario)})


@app.post("/api/me/encerrar-sessoes")
@requer_login(permitir_troca_pendente=True)
def encerrar_sessoes():
    """Sair de todos os dispositivos. Devolve um token novo para este."""
    usuario = extras.encerrar_sessoes(banco(), g.usuario["id"])
    return jsonify({"token": gerar_token(usuario), "usuario": _usuario_resposta(usuario)})


@app.get("/api/me/dados")
@requer_login(permitir_troca_pendente=True)
def meus_dados():
    """LGPD: exporta os dados pessoais do usuário (cadastro, acessos e conversas com a IA)."""
    conexao = banco()
    dados = {
        "gerado_em": extras.agora(),
        "usuario": _usuario_resposta(g.usuario),
        "auditoria": auditoria.listar(conexao, id_usuario=g.usuario["id"], por_pagina=500)["itens"],
        "conversas_ia": conversas.dados_do_usuario(conexao, g.usuario["id"]),
    }
    return _arquivo(json.dumps(dados, ensure_ascii=False, indent=2, default=str),
                    f"meus-dados-smart-stock-{g.usuario['id']}.json", "application/json")


@app.post("/api/senha/esqueci")
@limitar("esqueci", 5, 300)
def esqueci_senha():
    """Envia por e-mail um link para redefinir a senha (resposta sempre igual, para não revelar e-mails)."""
    email = str(_corpo().get("email", "")).strip()
    conexao = banco()
    usuario = extras.usuario_por_email(conexao, email)
    if usuario:
        base = os.getenv("APP_URL") or request.host_url.rstrip("/")
        link = f"{base}/login.html?redefinir={gerar_token_redefinicao(usuario)}"
        email_service.enviar(usuario["email"], "Smart Stock — redefinir senha", (
            f"Olá, {usuario['nome']}!\n\n"
            f"Para criar uma nova senha, abra o link abaixo (vale por 1 hora e só pode ser usado uma vez):\n\n{link}\n\n"
            "Se não foi você, ignore este e-mail: sua senha continua a mesma."
        ))
        with conexao:
            auditoria.registrar(conexao, "pedir_redefinicao", "usuario", usuario["id"],
                                usuario={"id": usuario["id"], "nome": usuario["nome"]})
    return jsonify({"mensagem": "Se o e-mail estiver cadastrado, enviamos um link para criar uma nova senha."})


@app.post("/api/senha/redefinir")
@limitar("redefinir", 10, 300)
def redefinir_senha():
    """Cria a nova senha a partir do link recebido por e-mail."""
    dados = _corpo()
    identidade, erro = ler_token_redefinicao(str(dados.get("token", "")))
    if erro:
        return _erro(erro)
    usuario = extras.redefinir_senha_com_token(banco(), identidade[0], identidade[1], dados.get("nova_senha"))
    return jsonify({"alterada": True, "token": gerar_token(usuario), "usuario": _usuario_resposta(usuario)})


@app.get("/api/usuarios")
@requer_login("admin")
def usuarios():
    """Usuários do sistema (inclui inativos)."""
    return jsonify(extras.listar_usuarios(banco()))


@app.post("/api/usuarios")
@requer_login("admin")
def criar_usuario():
    """Criar usuário (a pessoa troca a senha no primeiro acesso)."""
    dados = _corpo()
    usuario = extras.criar_usuario(banco(), dados.get("nome"), dados.get("email"), dados.get("senha"), dados.get("perfil"))
    return jsonify(usuario), 201


@app.put("/api/usuarios/<int:id_usuario>")
@requer_login("admin")
def atualizar_usuario(id_usuario):
    """Alterar nome, perfil ou ativar/desativar."""
    return jsonify(extras.atualizar_usuario(banco(), id_usuario, _corpo(), g.usuario["id"]))


@app.post("/api/usuarios/<int:id_usuario>/redefinir-senha")
@requer_login("admin")
def redefinir_senha_usuario(id_usuario):
    """Gera uma senha temporária (mostrada uma única vez)."""
    return jsonify({"senha_temporaria": extras.redefinir_senha_por_admin(banco(), id_usuario)})


@app.post("/api/usuarios/<int:id_usuario>/anonimizar")
@requer_login("admin")
def anonimizar_usuario(id_usuario):
    """LGPD: remove nome e e-mail de um ex-colaborador e desativa a conta."""
    return jsonify(extras.anonimizar_usuario(banco(), id_usuario, g.usuario["id"]))


# ==========================================
# BUSCA, NOTIFICAÇÕES, PLANILHAS E FORNECEDOR
# ==========================================

@app.get("/api/busca")
@requer_login()
def busca_global():
    """Busca global (Ctrl+K): produtos, fornecedores, pedidos, ações e telas (?q=)."""
    return jsonify(central.buscar(banco(), request.args.get("q", "")[:80], g.usuario))


@app.get("/api/notificacoes")
@requer_login()
def listar_notificacoes():
    """Avisos do momento: sem estoque, compras e pedidos atrasados, recebimentos, anomalias e bloqueios."""
    return jsonify(central.notificacoes(banco(), g.usuario))


# ---------- Fotos dos produtos ----------
# Ficam em /api/imagens (e não em /api/produtos) porque, no Docker, o gateway manda
# /api/produtos para o serviço C#. A leitura não pede login: a foto é usada direto
# em <img>, que não envia o token; a versão na URL deixa o navegador guardar em cache.

@app.get("/api/imagens/produtos")
@requer_login()
def versoes_das_fotos():
    """{sku: versão} dos produtos que têm foto."""
    return jsonify(imagens.versoes(banco()))


@app.get("/api/imagens/produtos/<sku>")
def foto_do_produto(sku):
    """Foto do produto em WebP. ?tam=mini devolve a miniatura quadrada (200 px)."""
    achada = imagens.obter(banco(), sku, miniatura=request.args.get("tam") == "mini")
    if achada is None:
        return _erro("Este produto não tem foto.", 404)
    conteudo, tipo, versao = achada
    resposta = Response(conteudo, mimetype=tipo)
    etag = f'"{sku}-{versao}-{request.args.get("tam", "foto")}"'
    resposta.headers["ETag"] = etag
    if request.headers.get("If-None-Match") == etag:
        return Response(status=304, headers={"ETag": etag})
    # Com ?v= a URL muda quando a foto muda: pode guardar por um ano
    resposta.headers["Cache-Control"] = ("public, max-age=31536000, immutable"
                                        if request.args.get("v") == str(versao) else "no-cache")
    return resposta


@app.put("/api/imagens/produtos/<sku>")
@requer_login("admin")
def enviar_foto(sku):
    """Envia ou troca a foto (multipart, campo 'imagem'; JPG, PNG, WebP ou GIF até 8 MB)."""
    arquivo = request.files.get("imagem")
    conteudo = arquivo.read(imagens.LIMITE_BYTES + 1) if arquivo else b""
    return jsonify(imagens.salvar(banco(), sku, conteudo, g.usuario["nome"]))


@app.delete("/api/imagens/produtos/<sku>")
@requer_login("admin")
def remover_foto(sku):
    """Remove a foto do produto."""
    imagens.remover(banco(), sku)
    return jsonify({"ok": True})


@app.get("/api/painel/hoje")
@requer_login()
def painel_hoje():
    """Topo do dashboard: o que comprar, quanto está parado e quais entregas estão atrasadas."""
    return jsonify(central.hoje(banco()))


@app.get("/api/painel/fornecedores/<id_fornecedor>")
@requer_login()
def painel_fornecedor(id_fornecedor):
    """Painel de um fornecedor: produtos, pedidos, prazo real e entregas no prazo."""
    painel = central.painel_fornecedor(banco(), id_fornecedor)
    if painel is None:
        return _erro("Fornecedor não encontrado.", 404)
    return jsonify(painel)


@app.get("/api/planilhas/produtos.xlsx")
@requer_login()
def exportar_produtos_planilha():
    """Todos os produtos em Excel (dá para editar e importar de volta)."""
    conexao = banco()
    conteudo = planilhas.exportar_produtos(stock_db.listar_produtos(conexao), stock_db.listar_fornecedores(conexao))
    return _arquivo(conteudo, f"produtos-{extras.agora()[:10]}.xlsx", XLSX)


@app.get("/api/planilhas/produtos/modelo.xlsx")
@requer_login()
def modelo_planilha():
    """Planilha modelo para importar produtos."""
    return _arquivo(planilhas.modelo(stock_db.listar_fornecedores(banco())), "modelo-produtos.xlsx", XLSX)


@app.post("/api/planilhas/produtos")
@requer_login("admin")
def importar_produtos_planilha():
    """Importar produtos (.xlsx ou .csv). Sem ?confirmar=1 só mostra a prévia; com erro, nada é gravado."""
    arquivo = request.files.get("arquivo")
    if arquivo is None or not arquivo.filename:
        return _erro("Envie o arquivo no campo 'arquivo'.")
    conteudo = arquivo.read(5 * 1024 * 1024 + 1)
    if len(conteudo) > 5 * 1024 * 1024:
        return _erro("Arquivo maior que 5 MB.")
    conexao = banco()
    linhas = planilhas.ler(conteudo, arquivo.filename)
    for linha in linhas:
        linha["responsavel"] = g.usuario["nome"]
    confirmar = request.args.get("confirmar") in ("1", "true", "sim")
    resultado = planilhas.importar(conexao, linhas, confirmar=confirmar)
    if resultado["gravado"]:
        with conexao:
            auditoria.registrar(conexao, "importar", "produto", arquivo.filename,
                                depois={"criados": resultado["criar"], "atualizados": resultado["atualizar"]})
    return jsonify(resultado)


# ==========================================
# AUDITORIA E ADMINISTRAÇÃO
# ==========================================

@app.get("/api/auditoria")
@requer_login("admin")
def listar_auditoria():
    """Trilha de auditoria com filtros (?entidade=&acao=&usuario=&chave=&inicio=&fim=&pagina=)."""
    a = request.args
    resultado = auditoria.listar(
        banco(), entidade=a.get("entidade"), acao=a.get("acao"), usuario=a.get("usuario"), chave=a.get("chave"),
        inicio=a.get("inicio"), fim=a.get("fim"), pagina=a.get("pagina", 1, type=int),
        por_pagina=a.get("por_pagina", 50, type=int))
    return jsonify({**resultado, **auditoria.resumo_filtros(banco())})


@app.get("/api/auditoria/exportar.csv")
@requer_login("admin")
def exportar_auditoria():
    """Auditoria filtrada em CSV (abre no Excel)."""
    import csv
    import io
    a = request.args
    itens = auditoria.listar(banco(), entidade=a.get("entidade"), acao=a.get("acao"), usuario=a.get("usuario"),
                             chave=a.get("chave"), inicio=a.get("inicio"), fim=a.get("fim"), por_pagina=500)["itens"]
    saida = io.StringIO()
    escritor = csv.writer(saida, delimiter=";")
    escritor.writerow(["Data/hora", "Usuário", "Ação", "Entidade", "Chave", "Antes", "Depois", "IP", "Serviço"])
    for i in itens:
        escritor.writerow([i["data_hora"], i["usuario"] or "", i["acao"], i["entidade"], i["chave"] or "",
                           json.dumps(i["antes"], ensure_ascii=False) if i["antes"] else "",
                           json.dumps(i["depois"], ensure_ascii=False) if i["depois"] else "", i["ip"] or "", i["servico"]])
    return _arquivo("\ufeff" + saida.getvalue(), "auditoria.csv", "text/csv; charset=utf-8")


@app.get("/api/admin/backups")
@requer_login("admin")
def listar_backups():
    """Backups disponíveis e o banco em uso."""
    return jsonify({"banco": conexao_db.descrever(app.config["DB_PATH"]), "backups": backup.listar()})


@app.post("/api/admin/backups")
@requer_login("admin")
def criar_backup():
    """Fazer um backup agora."""
    try:
        arquivo = backup.fazer_backup(app.config["DB_PATH"])
    except Exception as erro:
        return _erro(f"Não foi possível fazer o backup: {erro}", 500)
    conexao = banco()
    with conexao:
        auditoria.registrar(conexao, "backup", "sistema", arquivo.name)
    return jsonify({"arquivo": arquivo.name, "backups": backup.listar()}), 201


# ==========================================
# BANCO DE DADOS
# ==========================================

@app.get("/api/dados")
@requer_login()
def todos_os_dados():
    """Tudo o que as telas precisam numa chamada só."""
    conexao = banco()

    return jsonify({
        "produtos": stock_db.listar_produtos(conexao),
        "fornecedores": stock_db.listar_fornecedores(conexao),
        "movimentacoes": stock_db.listar_movimentacoes(conexao),
        "kpis": stock_db.kpis(conexao),
        "imagens": imagens.versoes(conexao)
    })


@app.get("/api/produtos")
@requer_login()
def produtos():
    return jsonify(stock_db.listar_produtos(banco()))


@app.post("/api/produtos")
@requer_login("admin")
def criar_produto():
    return jsonify(stock_db.criar_produto(banco(), {**_corpo(), "responsavel": g.usuario["nome"]})), 201


@app.get("/api/produtos/<sku>")
@requer_login()
def produto(sku):
    conexao = banco()
    return jsonify({
        **stock_db.buscar_produto(conexao, sku),
        "movimentacoes": stock_db.listar_movimentacoes(conexao, sku=sku)
    })


@app.put("/api/produtos/<sku>")
@requer_login("admin")
def atualizar_produto(sku):
    return jsonify(stock_db.atualizar_produto(banco(), sku, {**_corpo(), "responsavel": g.usuario["nome"]}))


@app.delete("/api/produtos/<sku>")
@requer_login("admin")
def excluir_produto(sku):
    stock_db.excluir_produto(banco(), sku)
    return jsonify({"excluido": True})


@app.get("/api/movimentacoes")
@requer_login()
def movimentacoes():
    return jsonify(stock_db.listar_movimentacoes(
        banco(), sku=request.args.get("sku"), limite=request.args.get("limite", type=int)
    ))


@app.post("/api/movimentacoes")
@requer_login()
def registrar_movimentacao():
    # O responsável é sempre quem está logado.
    dados = {**_corpo(), "responsavel": g.usuario["nome"]}
    return jsonify(stock_db.registrar_movimentacao(banco(), dados)), 201


@app.get("/api/fornecedores")
@requer_login()
def fornecedores():
    return jsonify(stock_db.listar_fornecedores(banco()))


@app.post("/api/fornecedores")
@requer_login("admin")
def criar_fornecedor():
    return jsonify(stock_db.criar_fornecedor(banco(), _corpo())), 201


@app.get("/api/kpis")
@requer_login()
def kpis():
    return jsonify(stock_db.kpis(banco()))


@app.get("/api/alertas")
@requer_login()
def alertas():
    return jsonify(stock_db.alertas(banco()))


# ==========================================
# PREVISÃO E COMPRAS
# ==========================================

def _previsao():
    conexao = banco()
    produtos_db = stock_db.listar_produtos(conexao)
    movimentos_db = stock_db.listar_movimentacoes(conexao)
    return forecast.prever(produtos_db, movimentos_db), movimentos_db


@app.get("/api/previsao")
@requer_login()
def previsao():
    resultado, movimentos_db = _previsao()
    return jsonify({
        **resultado,
        "resumo": forecast.resumo(resultado),
        "anomalias": forecast.anomalias(movimentos_db)
    })


@app.get("/api/pedidos")
@requer_login()
def pedidos():
    return jsonify(orders.listar_pedidos(banco()))


@app.get("/api/pedidos/sugestoes")
@requer_login()
def sugestoes_de_pedido():
    return jsonify(orders.sugestoes(banco()))


@app.post("/api/pedidos")
@requer_login("admin")
def criar_pedido():
    dados = _corpo()
    pedido = orders.criar_pedido(banco(), dados.get("id_fornecedor"), dados.get("itens"),
                                 g.usuario["nome"], dados.get("observacao"))
    return jsonify(pedido), 201


@app.post("/api/pedidos/gerar")
@requer_login("admin")
def gerar_pedidos():
    criados = orders.gerar_pedidos_sugeridos(banco(), g.usuario["nome"], _corpo().get("fornecedores"))
    return jsonify(criados), 201


@app.post("/api/pedidos/<id_pedido>/<acao>")
@requer_login()
def acao_pedido(id_pedido, acao):
    # Operador pode receber; enviar e cancelar são do administrador.
    if acao in ("enviar", "cancelar") and g.usuario["perfil"] != "admin":
        return _erro("Seu perfil não tem permissão para esta ação.", 403)
    return jsonify(orders.mudar_status(banco(), id_pedido, acao, g.usuario["nome"]))


@app.get("/api/pedidos/<id_pedido>/pdf")
@requer_login()
def pedido_pdf(id_pedido):
    pedido = orders.buscar_pedido(banco(), id_pedido)
    return _arquivo(exports.pedido_pdf(pedido), f"{id_pedido}.pdf", "application/pdf")


@app.get("/api/pedidos/<id_pedido>/xlsx")
@requer_login()
def pedido_xlsx(id_pedido):
    pedido = orders.buscar_pedido(banco(), id_pedido)
    return _arquivo(exports.pedido_xlsx(pedido), f"{id_pedido}.xlsx", XLSX)


# ==========================================
# RELATÓRIOS
# ==========================================

def _relatorio():
    conexao = banco()
    produtos_db = stock_db.listar_produtos(conexao)
    movimentos_db = stock_db.listar_movimentacoes(conexao)
    return reports.relatorio_completo(produtos_db, movimentos_db), forecast.prever(produtos_db, movimentos_db)


@app.get("/api/relatorios")
@requer_login()
def relatorios():
    return jsonify(_relatorio()[0])


@app.get("/api/relatorios/exportar.xlsx")
@requer_login()
def relatorio_xlsx():
    relatorio, previsao_atual = _relatorio()
    return _arquivo(exports.relatorio_xlsx(relatorio, previsao_atual),
                    f"relatorio-estoque-{relatorio['data_referencia']}.xlsx", XLSX)


@app.get("/api/relatorios/exportar.pdf")
@requer_login()
def relatorio_pdf():
    relatorio, previsao_atual = _relatorio()
    return _arquivo(exports.relatorio_pdf(relatorio, previsao_atual),
                    f"relatorio-estoque-{relatorio['data_referencia']}.pdf", "application/pdf")


# ==========================================
# ASSISTENTE (SMART AI)
# ==========================================

def _contexto_do_banco():
    conexao = banco()
    return stock_db.listar_produtos(conexao), stock_db.listar_movimentacoes(conexao)


@app.post("/api/chat")
@requer_login()
def chat():
    dados = _corpo()
    mensagem = str(dados.get("mensagem", "")).strip()

    if not mensagem:
        return _erro("Envie uma mensagem.")

    if len(mensagem) > LIMITE_MENSAGEM:
        return _erro(f"A mensagem pode ter no máximo {LIMITE_MENSAGEM} caracteres.")

    conexao = banco()
    id_usuario = g.usuario["id"]
    conversa_id = dados.get("conversa_id")
    conversa_atual = conversas.buscar(conexao, conversa_id, id_usuario) if conversa_id else None

    if conversa_atual is None:
        conversa_id = conversas.criar(conexao, id_usuario)
        conversa_atual = {}

    # Compatibilidade: a tela pode mandar os próprios dados (sem banco)
    if dados.get("contexto"):
        contexto = dados["contexto"]
        resposta, modo = perguntar_ia(mensagem, contexto.get("produtos"), contexto.get("movimentacoes"))
        conversas.salvar_mensagem(conexao, conversa_id, mensagem, resposta, {"modo": modo})
        return jsonify({"resposta": resposta, "modo": modo, "conversa_id": conversa_id, "sugestoes": [], "acoes": []})

    resultado = conversar(
        conexao, mensagem,
        usuario=g.usuario,
        contexto=conversa_atual.get("contexto"),
        historico=conversa_atual.get("mensagens"),
        pagina=str(dados.get("pagina") or "")[:30] or None,
        sku=str(dados.get("sku") or "")[:20] or None,
    )

    extras_resposta = {"modo": resultado["modo"], "sugestoes": resultado["sugestoes"], "acoes": resultado["acoes"]}
    conversas.salvar_mensagem(conexao, conversa_id, mensagem, resultado["texto"], extras_resposta, resultado["contexto"])

    return jsonify({
        "resposta": resultado["texto"],
        "modo": resultado["modo"],
        "conversa_id": conversa_id,
        "sugestoes": resultado["sugestoes"],
        "acoes": resultado["acoes"],
        "intencao": resultado["intencao"],
    })


@app.get("/api/assistente/boas-vindas")
@requer_login()
def assistente_boas_vindas():
    return jsonify(boas_vindas(
        banco(), g.usuario,
        pagina=request.args.get("pagina"),
        sku=request.args.get("sku"),
    ))


@app.route("/api/insights", methods=["GET", "POST"])
@requer_login()
def insights():
    contexto = _corpo()

    if contexto.get("produtos"):
        produtos_ctx, movimentos_ctx = contexto.get("produtos"), contexto.get("movimentacoes")
        previsao_atual = None
    else:
        produtos_ctx, movimentos_ctx = _contexto_do_banco()
        previsao_atual = forecast.prever(produtos_ctx, movimentos_ctx)

    return jsonify({
        "insights": gerar_insights(
            normalizar_produtos(produtos_ctx),
            normalizar_movimentacoes(movimentos_ctx),
            previsao=previsao_atual
        )
    })


@app.get("/api/conversas")
@requer_login()
def listar_conversas():
    """Conversas do usuário logado com o Smart AI."""
    return jsonify(conversas.listar(banco(), g.usuario["id"]))


@app.get("/api/conversas/<conversa_id>")
@requer_login()
def conversa(conversa_id):
    """Uma conversa (só do próprio usuário)."""
    encontrada = conversas.buscar(banco(), conversa_id, g.usuario["id"])
    if encontrada is None:
        return _erro("Conversa não encontrada.", 404)
    return jsonify(encontrada)


@app.delete("/api/conversas/<conversa_id>")
@requer_login()
def apagar_conversa(conversa_id):
    """Apagar uma conversa (só do próprio usuário)."""
    if not conversas.excluir(banco(), conversa_id, g.usuario["id"]):
        return _erro("Conversa não encontrada.", 404)
    return jsonify({"excluida": True})


# ==========================================
# FRONT-END (mesma origem que a API)
# ==========================================

@app.get("/")
def inicio():
    return send_from_directory(PASTA_FRONTEND, "login.html")


@app.get("/<path:arquivo>")
def arquivos(arquivo):
    return send_from_directory(PASTA_FRONTEND, arquivo)


_backup_iniciado = False


@app.before_request
def modo_demonstracao():
    """MODO_DEMO: banco volta ao original todo dia e ações sensíveis ficam bloqueadas."""
    if not demo.ativo():
        return None
    if not request.path.startswith("/api/"):
        return None
    if demo.resetar_se_preciso(app.config["DB_PATH"]):
        print("  Demonstração: banco recriado a partir do SQL original.")
    if demo.bloqueado(request.method, request.path):
        return _erro("Esta ação fica desativada na demonstração online. Rode o projeto localmente para usá-la.", 403)
    return None


@app.before_request
def iniciar_rotinas():
    """Na primeira requisição: backup diário e limpeza da auditoria antiga (fora dos testes)."""
    global _backup_iniciado
    if _backup_iniciado or app.config.get("TESTING"):
        return
    _backup_iniciado = True
    backup.iniciar_automatico(app.config["DB_PATH"])
    dias = os.getenv("AUDITORIA_RETENCAO_DIAS")
    if dias:
        try:
            auditoria.limpar_antigos(banco(), int(dias))
        except Exception as erro:
            print(f"  Aviso: limpeza da auditoria falhou ({erro})")


if __name__ == "__main__":
    porta = int(os.getenv("PORTA", os.getenv("PORT", "5000")))
    host = os.getenv("HOST", "127.0.0.1")
    destino = app.config["DB_PATH"]

    if "--reset-db" in sys.argv:
        stock_db.criar_banco(destino, sobrescrever=True)
        print("  Banco recriado a partir de", stock_db.ARQUIVO_SQL.name)
    else:
        stock_db.criar_banco(destino)

    if "--backup" in sys.argv:
        print("  Backup criado em", backup.fazer_backup(destino))
        sys.exit(0)

    if "--exportar-copia" in sys.argv:
        copia = stock_db.exportar_copia_js(PASTA_FRONTEND / "data" / "base.js")
        print("  Cópia para uso sem servidor gerada em", copia)
        sys.exit(0)

    print("\n  Smart Stock Manager + Smart AI")
    print(f"  Sistema: http://127.0.0.1:{porta}")
    print(f"  Banco:   {conexao_db.descrever(destino)}")
    print(f"  API:     http://127.0.0.1:{porta}/api/docs")
    print(f"  Modo da IA: {'OpenAI' if ia_ativa() else 'local (sem chave)'}")
    print(f"  E-mail: {'SMTP configurado' if email_service.configurado() else 'não configurado (e-mails ficam em ai/logs/emails)'}")
    if not os.getenv("SECRET_KEY"):
        print("  Aviso: defina SECRET_KEY no .env para os logins sobreviverem a reinícios.")
    elif len(os.getenv("SECRET_KEY")) < 32:
        print("  Aviso: a SECRET_KEY precisa de pelo menos 32 caracteres (os serviços Java e C# recusam chaves curtas).")
    print()

    app.run(host=host, port=porta, debug=False, threaded=True)
