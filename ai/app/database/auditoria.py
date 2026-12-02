# ==========================================
# SMART STOCK MANAGER — trilha de auditoria
# ==========================================
#
# Toda alteração relevante grava quem fez, quando, de onde, o que mudou (antes → depois).
# A gravação acontece na mesma transação da alteração: se a alteração falhar, a auditoria some junto.
# Os serviços Java e C# gravam na mesma tabela (coluna "servico").

import json
from datetime import datetime, timedelta

CAMPOS_SENSIVEIS = {"senha", "senha_hash", "token"}


def _agora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _quem():
    """Usuário e IP da requisição atual (quando houver uma)."""
    try:
        from flask import g, has_request_context, request
    except ImportError:
        return None, None, None
    if not has_request_context():
        return None, None, None
    usuario = getattr(g, "usuario", None) or {}
    ip = request.headers.get("X-Forwarded-For", request.remote_addr or "").split(",")[0].strip()
    return usuario.get("id"), usuario.get("nome"), ip or None


def _json(dados):
    if dados is None:
        return None
    limpo = {k: ("***" if k in CAMPOS_SENSIVEIS else v) for k, v in dict(dados).items()}
    return json.dumps(limpo, ensure_ascii=False, default=str)


def diferencas(antes, depois):
    """Só os campos que mudaram: ({campo: antigo}, {campo: novo})."""
    mudou = [c for c in depois if c in antes and antes[c] != depois[c]]
    return {c: antes[c] for c in mudou}, {c: depois[c] for c in mudou}


def registrar(conexao, acao, entidade, chave=None, antes=None, depois=None, usuario=None):
    """Grava um evento. Não confirma a transação: quem chama controla (with conexao:)."""
    id_usuario, nome, ip = _quem()
    if usuario:
        id_usuario, nome = usuario.get("id", id_usuario), usuario.get("nome", nome)
    conexao.execute(
        """INSERT INTO auditoria (data_hora, id_usuario, usuario, acao, entidade, chave, antes, depois, ip, servico)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'python')""",
        (_agora(), id_usuario, nome, acao, entidade, None if chave is None else str(chave),
         _json(antes), _json(depois), ip)
    )


def listar(conexao, entidade=None, acao=None, usuario=None, chave=None, inicio=None, fim=None,
           id_usuario=None, pagina=1, por_pagina=50):
    filtros, parametros = [], []
    for coluna, valor in (("entidade", entidade), ("acao", acao), ("chave", chave), ("id_usuario", id_usuario)):
        if valor not in (None, ""):
            filtros.append(f"{coluna} = ?")
            parametros.append(valor)
    if usuario:
        filtros.append("lower(usuario) LIKE ?")
        parametros.append(f"%{str(usuario).lower()}%")
    if inicio:
        filtros.append("data_hora >= ?")
        parametros.append(f"{inicio} 00:00:00")
    if fim:
        filtros.append("data_hora <= ?")
        parametros.append(f"{fim} 23:59:59")

    onde = (" WHERE " + " AND ".join(filtros)) if filtros else ""
    total = conexao.execute(f"SELECT COUNT(*) FROM auditoria{onde}", parametros).fetchone()[0]

    por_pagina = max(1, min(int(por_pagina or 50), 500))
    pagina = max(1, int(pagina or 1))
    linhas = conexao.execute(
        f"SELECT * FROM auditoria{onde} ORDER BY data_hora DESC, id_auditoria DESC LIMIT ? OFFSET ?",
        [*parametros, por_pagina, (pagina - 1) * por_pagina]
    ).fetchall()

    itens = []
    for linha in linhas:
        item = dict(linha)
        for campo in ("antes", "depois"):
            item[campo] = json.loads(item[campo]) if item[campo] else None
        itens.append(item)

    return {"itens": itens, "total": total, "pagina": pagina, "por_pagina": por_pagina}


def resumo_filtros(conexao):
    return {
        "entidades": [l[0] for l in conexao.execute("SELECT DISTINCT entidade FROM auditoria ORDER BY entidade")],
        "acoes": [l[0] for l in conexao.execute("SELECT DISTINCT acao FROM auditoria ORDER BY acao")],
    }


def limpar_antigos(conexao, dias):
    """Retenção: apaga eventos com mais de N dias."""
    limite = (datetime.now() - timedelta(days=int(dias))).strftime("%Y-%m-%d %H:%M:%S")
    with conexao:
        cursor = conexao.execute("DELETE FROM auditoria WHERE data_hora < ?", (limite,))
    return cursor.rowcount
