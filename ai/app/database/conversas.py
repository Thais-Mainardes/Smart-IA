# ==========================================
# SMART STOCK MANAGER — conversas do Smart AI
# ==========================================
#
# Guardadas no banco, uma por usuário: cada pessoa só vê e apaga as próprias conversas.

import json
import uuid
from datetime import datetime


def _agora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def criar(conexao, id_usuario, titulo="Nova conversa"):
    id_conversa = str(uuid.uuid4())
    agora = _agora()
    with conexao:
        conexao.execute(
            """INSERT INTO conversas (id_conversa, id_usuario, titulo, contexto, criada_em, atualizada_em)
               VALUES (?, ?, ?, NULL, ?, ?)""",
            (id_conversa, id_usuario, titulo, agora, agora)
        )
    return id_conversa


def buscar(conexao, id_conversa, id_usuario):
    """A conversa com as mensagens, ou None se não existir ou for de outra pessoa."""
    linha = conexao.execute(
        "SELECT * FROM conversas WHERE id_conversa = ? AND id_usuario = ?", (id_conversa, id_usuario)
    ).fetchone()
    if linha is None:
        return None

    conversa = dict(linha)
    conversa["id"] = conversa["id_conversa"]
    conversa["contexto"] = json.loads(conversa["contexto"]) if conversa["contexto"] else None
    conversa["mensagens"] = []
    for m in conexao.execute(
        "SELECT * FROM mensagens_ia WHERE id_conversa = ? ORDER BY id_mensagem", (id_conversa,)
    ):
        registro = {"data": m["data_hora"], "mensagem": m["mensagem"], "resposta": m["resposta"]}
        registro.update(json.loads(m["extras"]) if m["extras"] else {})
        conversa["mensagens"].append(registro)
    return conversa


def listar(conexao, id_usuario):
    return [
        {"id": l["id_conversa"], "titulo": l["titulo"], "criada_em": l["criada_em"],
         "atualizada_em": l["atualizada_em"], "total_mensagens": l["total"]}
        for l in conexao.execute(
            """SELECT c.id_conversa, c.titulo, c.criada_em, c.atualizada_em, COUNT(m.id_mensagem) AS total
               FROM conversas c LEFT JOIN mensagens_ia m ON m.id_conversa = c.id_conversa
               WHERE c.id_usuario = ?
               GROUP BY c.id_conversa, c.titulo, c.criada_em, c.atualizada_em
               ORDER BY c.atualizada_em DESC""",
            (id_usuario,)
        )
    ]


def salvar_mensagem(conexao, id_conversa, mensagem, resposta, extras=None, contexto=None):
    agora = _agora()
    with conexao:
        conexao.execute(
            "INSERT INTO mensagens_ia (id_conversa, data_hora, mensagem, resposta, extras) VALUES (?, ?, ?, ?, ?)",
            (id_conversa, agora, mensagem, resposta, json.dumps(extras, ensure_ascii=False, default=str) if extras else None)
        )
        conexao.execute(
            """UPDATE conversas SET atualizada_em = ?,
                   titulo = CASE WHEN titulo = 'Nova conversa' THEN ? ELSE titulo END,
                   contexto = COALESCE(?, contexto)
               WHERE id_conversa = ?""",
            (agora, mensagem[:60], json.dumps(contexto, ensure_ascii=False, default=str) if contexto is not None else None,
             id_conversa)
        )


def excluir(conexao, id_conversa, id_usuario):
    with conexao:
        if conexao.execute(
            "SELECT 1 FROM conversas WHERE id_conversa = ? AND id_usuario = ?", (id_conversa, id_usuario)
        ).fetchone() is None:
            return False
        conexao.execute("DELETE FROM mensagens_ia WHERE id_conversa = ?", (id_conversa,))
        conexao.execute("DELETE FROM conversas WHERE id_conversa = ?", (id_conversa,))
    return True


def dados_do_usuario(conexao, id_usuario):
    """Para a exportação de dados pessoais (LGPD)."""
    return [buscar(conexao, c["id"], id_usuario) for c in listar(conexao, id_usuario)]
