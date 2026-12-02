# ==========================================
# SMART STOCK MANAGER
# Autenticação por token
# ==========================================
#
# O login devolve um JWT (HS256, assinado com SECRET_KEY) válido por 12 horas.
# O front-end envia "Authorization: Bearer <token>".
#
# O mesmo token é aceito pelos microsserviços em Java (compras) e C# (cadastros),
# que só precisam da mesma SECRET_KEY — com pelo menos 32 caracteres.

import os
import secrets
import time
from functools import wraps

import jwt
from flask import current_app, g, jsonify, request

from app.database import extras
from app.database.sessao import banco


EMISSOR = "smart-stock"
VALIDADE_SEGUNDOS = 12 * 60 * 60

PERFIS = {
    "admin": "Administrador",
    "operador": "Operador",
}


def chave_secreta():
    chave = os.getenv("SECRET_KEY")
    if not chave:
        # Sem SECRET_KEY, gera uma por execução: os logins caem ao reiniciar.
        chave = current_app.config.setdefault("_CHAVE_TEMPORARIA", secrets.token_hex(32))
    return chave


def gerar_token(usuario):
    agora = int(time.time())
    return jwt.encode({
        "sub": str(usuario["id"]),
        "nome": usuario["nome"],
        "email": usuario["email"],
        "perfil": usuario["perfil"],
        # Versão da sessão: trocar a senha, mudar o perfil ou desativar invalida tokens antigos
        "ver": usuario.get("versao_token", 1),
        "iss": EMISSOR,
        "iat": agora,
        "exp": agora + VALIDADE_SEGUNDOS,
    }, chave_secreta(), algorithm="HS256")


def ler_token(token):
    """Devolve ((id, versao), erro)."""
    try:
        dados = jwt.decode(token, chave_secreta(), algorithms=["HS256"], issuer=EMISSOR)
    except jwt.ExpiredSignatureError:
        return None, "Sua sessão expirou. Entre de novo."
    except jwt.InvalidTokenError:
        return None, "Sessão inválida. Entre de novo."
    if dados.get("uso"):
        return None, "Sessão inválida. Entre de novo."
    try:
        return (int(dados["sub"]), int(dados.get("ver", 1))), None
    except (KeyError, ValueError):
        return None, "Sessão inválida. Entre de novo."


# ---------- Link de redefinição de senha (vale 1 hora e uma única vez) ----------

def gerar_token_redefinicao(usuario):
    agora = int(time.time())
    return jwt.encode({
        "sub": str(usuario["id"]), "ver": usuario["versao_token"], "uso": "redefinir_senha",
        "iss": EMISSOR, "iat": agora, "exp": agora + 3600,
    }, chave_secreta(), algorithm="HS256")


def ler_token_redefinicao(token):
    try:
        dados = jwt.decode(token, chave_secreta(), algorithms=["HS256"], issuer=EMISSOR)
    except jwt.ExpiredSignatureError:
        return None, "Este link expirou. Peça um novo."
    except jwt.InvalidTokenError:
        return None, "Link de redefinição inválido."
    if dados.get("uso") != "redefinir_senha":
        return None, "Link de redefinição inválido."
    return (int(dados["sub"]), int(dados["ver"])), None


def requer_login(*perfis, permitir_troca_pendente=False):
    """
    @requer_login() para qualquer usuário; @requer_login("admin") para restringir.
    Quem precisa trocar a senha só acessa as rotas com permitir_troca_pendente=True.
    """

    def decorador(funcao):
        @wraps(funcao)
        def interna(*args, **kwargs):
            cabecalho = request.headers.get("Authorization", "")
            token = cabecalho[7:] if cabecalho.startswith("Bearer ") else ""

            if not token:
                return jsonify({"erro": "Entre no sistema para continuar."}), 401

            identidade, erro = ler_token(token)
            if erro:
                return jsonify({"erro": erro}), 401

            id_usuario, versao = identidade
            usuario = extras.buscar_usuario(banco(), id_usuario)

            if usuario is None:
                return jsonify({"erro": "Usuário não encontrado ou desativado."}), 401

            if usuario["versao_token"] != versao:
                return jsonify({"erro": "Sua sessão foi encerrada (senha ou permissões alteradas). Entre de novo."}), 401

            if usuario["deve_trocar_senha"] and not permitir_troca_pendente:
                return jsonify({"erro": "Troque sua senha para continuar.", "trocar_senha": True}), 403

            if perfis and usuario["perfil"] not in perfis:
                return jsonify({"erro": "Seu perfil não tem permissão para esta ação."}), 403

            g.usuario = usuario
            return funcao(*args, **kwargs)

        return interna

    return decorador
