# ==========================================
# SMART STOCK MANAGER — documentação da API (OpenAPI 3 + Swagger UI)
# ==========================================
#
# Gerada a partir das próprias rotas do Flask: a primeira linha da docstring de cada
# função vira o resumo da rota. Assim a documentação nunca fica desatualizada.
#   /api/openapi.json   especificação
#   /api/docs           Swagger UI (dá para testar as rotas com o token)

import re

GRUPOS = [
    ("/api/login", "Acesso"), ("/api/logout", "Acesso"), ("/api/me", "Acesso"), ("/api/senha", "Acesso"),
    ("/api/usuarios", "Usuários"), ("/api/auditoria", "Auditoria"), ("/api/admin", "Administração"),
    ("/api/produtos", "Produtos"), ("/api/movimentacoes", "Movimentações"), ("/api/fornecedores", "Fornecedores"),
    ("/api/pedidos", "Compras"), ("/api/previsao", "Compras"), ("/api/relatorios", "Relatórios"),
    ("/api/kpis", "Indicadores"), ("/api/alertas", "Indicadores"), ("/api/dados", "Indicadores"),
    ("/api/chat", "Smart AI"), ("/api/conversas", "Smart AI"), ("/api/insights", "Smart AI"),
    ("/api/assistente", "Smart AI"), ("/api/status", "Sistema"),
]

PUBLICAS = {"/api/login", "/api/status", "/api/senha/esqueci", "/api/senha/redefinir"}

EXEMPLOS = {
    ("/api/login", "post"): {"email": "admin@smartstock.com", "senha": "123456"},
    ("/api/movimentacoes", "post"): {"sku": "SKU-1010", "tipo_movimentacao": "Entrada (Compra)", "quantidade": 10,
                                     "documento_ref": "NF-e 123"},
    ("/api/chat", "post"): {"mensagem": "Quando devo comprar?"},
    ("/api/pedidos/gerar", "post"): {"fornecedores": ["FOR-014"]},
    ("/api/fornecedores", "post"): {"razao_social": "Nova Distribuidora", "cnpj": "99.888.777/0001-66", "lead_time_dias": 5},
    ("/api/me/senha", "post"): {"senha_atual": "123456", "nova_senha": "NovaSenha2026"},
}


def _grupo(caminho):
    return next((nome for prefixo, nome in GRUPOS if caminho.startswith(prefixo)), "Outros")


def especificacao(app):
    caminhos = {}
    for regra in app.url_map.iter_rules():
        if not regra.rule.startswith("/api/") or regra.rule.startswith(("/api/docs", "/api/openapi")):
            continue
        caminho = re.sub(r"<(?:[a-z]+:)?([a-z_]+)>", r"{\1}", regra.rule)
        funcao = app.view_functions[regra.endpoint]
        documentacao = (funcao.__doc__ or "").strip().splitlines()
        resumo = documentacao[0].strip() if documentacao else regra.endpoint.replace("_", " ")
        parametros = [{"name": p, "in": "path", "required": True, "schema": {"type": "integer" if f"<int:{p}>" in regra.rule else "string"}}
                      for p in re.findall(r"<(?:[a-z]+:)?([a-z_]+)>", regra.rule)]

        for metodo in sorted(regra.methods - {"HEAD", "OPTIONS"}):
            operacao = {
                "tags": [_grupo(caminho)],
                "summary": resumo,
                "operationId": f"{regra.endpoint}_{metodo.lower()}",
                "parameters": parametros,
                "responses": {
                    "200": {"description": "Sucesso"},
                    "400": {"description": "Dados inválidos", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Erro"}}}},
                    "401": {"description": "Sem login ou sessão expirada"},
                    "403": {"description": "Sem permissão (ou troca de senha pendente)"},
                },
            }
            if metodo in ("POST", "PUT"):
                exemplo = EXEMPLOS.get((caminho, metodo.lower()), {})
                operacao["requestBody"] = {"required": False, "content": {"application/json": {
                    "schema": {"type": "object"}, "example": exemplo}}}
            if caminho in PUBLICAS:
                operacao["security"] = []
            caminhos.setdefault(caminho, {})[metodo.lower()] = operacao

    return {
        "openapi": "3.0.3",
        "info": {
            "title": "Smart Stock Manager — API Python",
            "version": "2.0.0",
            "description": ("Login, IA, previsão de demanda, relatórios, auditoria e administração.\n\n"
                            "Entre em **POST /api/login**, copie o `token` e clique em **Authorize**."),
        },
        "servers": [{"url": "/"}],
        "components": {
            "securitySchemes": {"bearer": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}},
            "schemas": {"Erro": {"type": "object", "properties": {"erro": {"type": "string"}}}},
        },
        "security": [{"bearer": []}],
        "tags": [{"name": nome} for nome in dict.fromkeys(n for _, n in GRUPOS)],
        "paths": dict(sorted(caminhos.items())),
    }


PAGINA = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<title>API — Smart Stock Manager</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.17.14/swagger-ui.css">
</head>
<body>
<div id="swagger-ui"></div>
<script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.17.14/swagger-ui-bundle.js"></script>
<script src="/api/docs/iniciar.js"></script>
</body>
</html>"""

INICIAR = """window.ui = SwaggerUIBundle({
  url: "/api/openapi.json",
  dom_id: "#swagger-ui",
  persistAuthorization: true,
  docExpansion: "none",
  tryItOutEnabled: true
});"""


def instalar(app):
    from flask import Response, jsonify

    @app.get("/api/openapi.json")
    def openapi():
        return jsonify(especificacao(app))

    @app.get("/api/docs")
    def documentacao():
        resposta = Response(PAGINA, mimetype="text/html")
        # O Swagger UI precisa de imagens embutidas e estilos próprios
        resposta.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data: https://cdn.jsdelivr.net; "
            "connect-src 'self'; frame-ancestors 'none'")
        return resposta

    @app.get("/api/docs/iniciar.js")
    def documentacao_js():
        return Response(INICIAR, mimetype="application/javascript")
