# ==========================================
# SMART STOCK MANAGER — métricas (Prometheus) e logs
# ==========================================
#
# GET /metrics no formato do Prometheus:
#   smartstock_http_requisicoes_total{metodo, rota, status}
#   smartstock_http_duracao_segundos (histograma por rota)
#   indicadores do negócio: produtos críticos, valor do estoque, pedidos em andamento, logins recusados
#
# Logs: uma linha por requisição, com id da requisição, usuário, status e tempo.
# LOG_FORMATO=json gera JSON (para Loki, ELK, Azure Monitor...).

import json
import logging
import os
import sys
import threading
import time
import uuid
from collections import defaultdict
from datetime import datetime, timedelta

LIMITES = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10)

_trava = threading.Lock()
_contagem = defaultdict(int)                     # (metodo, rota, status) -> n
_histograma = defaultdict(lambda: [0] * (len(LIMITES) + 1))  # rota -> buckets
_soma = defaultdict(float)
_inicio = time.time()

log = logging.getLogger("smartstock")


def configurar_logs():
    if log.handlers:
        return
    saida = logging.StreamHandler(sys.stdout)
    if os.getenv("LOG_FORMATO", "texto").lower() == "json":
        saida.setFormatter(_FormatoJson())
    else:
        saida.setFormatter(logging.Formatter("  %(asctime)s %(levelname)s %(message)s", "%H:%M:%S"))
    log.addHandler(saida)
    log.setLevel(os.getenv("LOG_NIVEL", "INFO").upper())
    log.propagate = False


class _FormatoJson(logging.Formatter):
    def format(self, registro):
        dados = {"momento": datetime.utcnow().isoformat(timespec="milliseconds") + "Z",
                 "nivel": registro.levelname, "mensagem": registro.getMessage(), "servico": "python-ai"}
        dados.update(getattr(registro, "extra_dados", {}))
        return json.dumps(dados, ensure_ascii=False)


def registrar(metodo, rota, status, segundos):
    with _trava:
        _contagem[(metodo, rota, status)] += 1
        buckets = _histograma[rota]
        for i, limite in enumerate(LIMITES):
            if segundos <= limite:
                buckets[i] += 1
        buckets[-1] += 1
        _soma[rota] += segundos


def instalar(app, banco):
    """Liga métricas, id de requisição e logs no Flask."""
    from flask import g, request

    configurar_logs()

    @app.before_request
    def _comecar():
        g._inicio = time.perf_counter()
        g.request_id = request.headers.get("X-Request-Id") or uuid.uuid4().hex[:16]

    @app.after_request
    def _terminar(resposta):
        inicio = getattr(g, "_inicio", None)
        if inicio is None:
            return resposta
        segundos = time.perf_counter() - inicio
        rota = request.url_rule.rule if request.url_rule else "outras"
        if rota.startswith("/api/") or rota == "/metrics":
            registrar(request.method, rota, resposta.status_code, segundos)
            usuario = (getattr(g, "usuario", None) or {}).get("email")
            nivel = logging.WARNING if resposta.status_code >= 500 else logging.INFO
            if not app.config.get("TESTING"):
                log.log(nivel, f"{request.method} {request.path} {resposta.status_code} {segundos * 1000:.0f}ms"
                        + (f" {usuario}" if usuario else ""),
                        extra={"extra_dados": {"request_id": g.request_id, "metodo": request.method, "rota": rota,
                                               "status": resposta.status_code, "ms": round(segundos * 1000, 1),
                                               "usuario": usuario}})
        resposta.headers["X-Request-Id"] = g.request_id
        return resposta

    @app.get("/metrics")
    def metricas():
        """Métricas no formato do Prometheus (proteja com METRICS_TOKEN se o servidor for público)."""
        from flask import Response, jsonify
        token = os.getenv("METRICS_TOKEN")
        if token and request.headers.get("Authorization") != f"Bearer {token}":
            return jsonify({"erro": "Não autorizado."}), 401
        return Response(texto(banco()), mimetype="text/plain; version=0.0.4; charset=utf-8")


def _escapar(valor):
    return str(valor).replace("\\", "\\\\").replace('"', '\\"')


def _negocio(conexao):
    agora = datetime.now()
    ontem = (agora - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
    linha = conexao.execute(
        """SELECT
               SUM(CASE WHEN estoque_atual <= estoque_minimo * 0.35 THEN 1 ELSE 0 END),
               SUM(CASE WHEN estoque_atual > estoque_minimo * 0.35 AND estoque_atual <= estoque_minimo THEN 1 ELSE 0 END),
               SUM(CASE WHEN estoque_atual <= 0 THEN 1 ELSE 0 END),
               SUM(estoque_atual * custo_unitario_brl),
               COUNT(*)
           FROM produtos"""
    ).fetchone()
    pedidos = conexao.execute("SELECT COUNT(*) FROM pedidos_compra WHERE status IN ('Aberto', 'Enviado')").fetchone()[0]
    recusados = conexao.execute(
        "SELECT COUNT(*) FROM auditoria WHERE acao IN ('login_falhou', 'bloqueio') AND data_hora >= ?", (ontem,)
    ).fetchone()[0]
    movimentos = conexao.execute("SELECT COUNT(*) FROM movimentacoes WHERE data_hora >= ?", (ontem,)).fetchone()[0]
    usuarios = conexao.execute("SELECT COUNT(*) FROM usuarios WHERE ativo = 1").fetchone()[0]
    return [
        ("smartstock_produtos", "Produtos cadastrados", linha[4]),
        ("smartstock_produtos_criticos", "Produtos com estoque crítico (até 35% do mínimo)", linha[0] or 0),
        ("smartstock_produtos_estoque_baixo", "Produtos no mínimo ou abaixo (não críticos)", linha[1] or 0),
        ("smartstock_produtos_sem_estoque", "Produtos zerados", linha[2] or 0),
        ("smartstock_valor_estoque_brl", "Valor do estoque a custo (R$)", round(float(linha[3] or 0), 2)),
        ("smartstock_pedidos_em_andamento", "Pedidos de compra abertos ou enviados", pedidos),
        ("smartstock_movimentacoes_24h", "Movimentações nas últimas 24 horas", movimentos),
        ("smartstock_logins_recusados_24h", "Logins recusados ou bloqueados nas últimas 24 horas", recusados),
        ("smartstock_usuarios_ativos", "Usuários ativos", usuarios),
    ]


def texto(conexao):
    linhas = [
        "# HELP smartstock_info Serviço Python do Smart Stock Manager",
        "# TYPE smartstock_info gauge",
        'smartstock_info{servico="python-ai"} 1',
        "# HELP smartstock_uptime_segundos Tempo desde que o serviço subiu",
        "# TYPE smartstock_uptime_segundos gauge",
        f"smartstock_uptime_segundos {time.time() - _inicio:.0f}",
        "# HELP smartstock_http_requisicoes_total Requisições HTTP por rota e status",
        "# TYPE smartstock_http_requisicoes_total counter",
    ]
    with _trava:
        contagem = dict(_contagem)
        histograma = {r: list(b) for r, b in _histograma.items()}
        soma = dict(_soma)

    for (metodo, rota, status), n in sorted(contagem.items()):
        linhas.append(f'smartstock_http_requisicoes_total{{metodo="{metodo}",rota="{_escapar(rota)}",status="{status}"}} {n}')

    linhas += ["# HELP smartstock_http_duracao_segundos Tempo de resposta por rota",
               "# TYPE smartstock_http_duracao_segundos histogram"]
    for rota, buckets in sorted(histograma.items()):
        r = _escapar(rota)
        for limite, n in zip(LIMITES, buckets):
            linhas.append(f'smartstock_http_duracao_segundos_bucket{{rota="{r}",le="{limite}"}} {n}')
        linhas.append(f'smartstock_http_duracao_segundos_bucket{{rota="{r}",le="+Inf"}} {buckets[-1]}')
        linhas.append(f'smartstock_http_duracao_segundos_sum{{rota="{r}"}} {soma[rota]:.6f}')
        linhas.append(f'smartstock_http_duracao_segundos_count{{rota="{r}"}} {buckets[-1]}')

    try:
        for nome, ajuda, valor in _negocio(conexao):
            linhas += [f"# HELP {nome} {ajuda}", f"# TYPE {nome} gauge", f"{nome} {valor}"]
    except Exception as erro:  # métricas nunca derrubam o serviço
        log.warning(f"métricas de negócio indisponíveis: {erro}")

    return "\n".join(linhas) + "\n"
