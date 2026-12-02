# ==========================================
# SMART STOCK MANAGER
# Usuários: login, senhas e permissões
# ==========================================
#
# Regras de segurança:
#   - senha forte (8+ caracteres, letras e números, diferente do e-mail/nome, fora das senhas óbvias)
#   - 5 tentativas erradas bloqueiam o usuário por 15 minutos
#   - usuários iniciais e senhas temporárias exigem troca no primeiro acesso
#   - trocar a senha, desativar ou redefinir invalida todas as sessões (versao_token)
#   - todo evento de acesso vai para a auditoria

import os
import re
import secrets
import string
from datetime import datetime, timedelta

from werkzeug.security import check_password_hash, generate_password_hash

from app.database import auditoria


MAX_TENTATIVAS = int(os.getenv("LOGIN_MAX_TENTATIVAS", "5"))
MINUTOS_BLOQUEIO = int(os.getenv("LOGIN_MINUTOS_BLOQUEIO", "15"))
SENHAS_OBVIAS = {
    "12345678", "123456789", "1234567890", "senha123", "senha1234", "password", "password1", "qwerty123",
    "abc12345", "admin123", "smartstock1", "11111111", "00000000", "mudar123",
}

# Usuários iniciais (troca de senha obrigatória no primeiro acesso)
USUARIOS_INICIAIS = [
    ("Administrador", "admin@smartstock.com", "123456", "admin"),
    ("Operador de Estoque", "operador@smartstock.com", "123456", "operador"),
]

PERFIS = ("admin", "operador")


def agora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _erro(mensagem, status=400):
    from app.database.stock_db import ErroDeNegocio
    return ErroDeNegocio(mensagem, status)


def modo_demo():
    return os.getenv("MODO_DEMO", "false").lower() in ("1", "true", "sim")


def exigir_troca_inicial():
    # Na demonstração online as contas públicas usam a senha conhecida
    return not modo_demo() and os.getenv("EXIGIR_TROCA_SENHA_INICIAL", "true").lower() == "true"


def criar_usuarios_iniciais(conexao):
    """Banco novo: cria os usuários de demonstração (as tabelas vêm das migrations)."""
    if conexao.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] == 0:
        trocar = 1 if exigir_troca_inicial() else 0
        for nome, email, senha, perfil in USUARIOS_INICIAIS:
            conexao.execute(
                """INSERT INTO usuarios (nome, email, senha_hash, perfil, criado_em, deve_trocar_senha)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (nome, email, generate_password_hash(senha), perfil, agora(), trocar)
            )
        conexao.commit()
        return

    # Bancos de versões anteriores: usuários de demonstração ainda com a senha padrão também precisam trocar
    if exigir_troca_inicial():
        for nome, email, senha, _perfil in USUARIOS_INICIAIS:
            usuario = conexao.execute(
                "SELECT id_usuario, senha_hash FROM usuarios WHERE lower(email) = ? AND deve_trocar_senha = 0 AND ultimo_login IS NULL",
                (email,)
            ).fetchone()
            if usuario and check_password_hash(usuario["senha_hash"], senha):
                conexao.execute("UPDATE usuarios SET deve_trocar_senha = 1 WHERE id_usuario = ?", (usuario["id_usuario"],))
        conexao.commit()


# ==========================================
# CONSULTAS
# ==========================================

def _publico(usuario):
    return {
        "id": usuario["id_usuario"],
        "nome": usuario["nome"],
        "email": usuario["email"],
        "perfil": usuario["perfil"],
        "ativo": bool(usuario["ativo"]),
        "deve_trocar_senha": bool(usuario["deve_trocar_senha"]),
        "ultimo_login": usuario["ultimo_login"],
        "bloqueado_ate": usuario["bloqueado_ate"] if usuario["bloqueado_ate"] and usuario["bloqueado_ate"] > agora() else None,
        "versao_token": usuario["versao_token"],
        "criado_em": usuario["criado_em"],
    }


def _linha(conexao, id_usuario):
    return conexao.execute("SELECT * FROM usuarios WHERE id_usuario = ?", (id_usuario,)).fetchone()


def buscar_usuario(conexao, id_usuario, incluir_inativos=False):
    usuario = _linha(conexao, id_usuario)
    if usuario is None or (not usuario["ativo"] and not incluir_inativos):
        return None
    return _publico(usuario)


def listar_usuarios(conexao, incluir_inativos=True):
    sql = "SELECT * FROM usuarios" + ("" if incluir_inativos else " WHERE ativo = 1") + " ORDER BY ativo DESC, nome"
    return [_publico(u) for u in conexao.execute(sql)]


# ==========================================
# SENHAS
# ==========================================

def validar_senha(senha, nome="", email=""):
    senha = str(senha or "")
    if len(senha) < 8:
        raise _erro("A senha precisa ter pelo menos 8 caracteres.")
    if not re.search(r"[A-Za-z]", senha) or not re.search(r"\d", senha):
        raise _erro("A senha precisa ter letras e números.")
    baixa = senha.lower()
    if baixa in SENHAS_OBVIAS:
        raise _erro("Essa senha é muito comum. Escolha outra.")
    usuario_email = str(email or "").lower().split("@")[0]
    if (usuario_email and len(usuario_email) >= 4 and usuario_email in baixa) or (nome and str(nome).lower().replace(" ", "") == baixa):
        raise _erro("A senha não pode conter o seu nome ou e-mail.")
    return senha


def senha_temporaria():
    alfabeto = string.ascii_letters + string.digits
    while True:
        senha = "".join(secrets.choice(alfabeto) for _ in range(10))
        if re.search(r"[A-Za-z]", senha) and re.search(r"\d", senha):
            return senha


# ==========================================
# LOGIN
# ==========================================

def autenticar(conexao, email, senha):
    """Devolve o usuário ou lança erro 401 (credenciais) / 423 (bloqueado)."""
    email = str(email or "").strip().lower()
    usuario = conexao.execute("SELECT * FROM usuarios WHERE lower(email) = ?", (email,)).fetchone()
    momento = agora()

    if usuario is None or not usuario["ativo"]:
        with conexao:
            auditoria.registrar(conexao, "login_falhou", "acesso", email, depois={"motivo": "usuario inexistente ou inativo"})
        raise _erro("E-mail ou senha incorretos.", 401)

    if usuario["bloqueado_ate"] and usuario["bloqueado_ate"] > momento:
        raise _erro(f"Usuário bloqueado por excesso de tentativas. Tente de novo às {usuario['bloqueado_ate'][11:16]}.", 423)

    if not check_password_hash(usuario["senha_hash"], str(senha or "")):
        tentativas = usuario["tentativas_falhas"] + 1
        bloqueio = None
        # Na demonstração ninguém consegue trancar as contas públicas (o limite por IP continua valendo)
        if tentativas >= MAX_TENTATIVAS and not modo_demo():
            bloqueio = (datetime.now() + timedelta(minutes=MINUTOS_BLOQUEIO)).strftime("%Y-%m-%d %H:%M:%S")
            tentativas = 0
        with conexao:
            conexao.execute(
                "UPDATE usuarios SET tentativas_falhas = ?, bloqueado_ate = ? WHERE id_usuario = ?",
                (tentativas, bloqueio, usuario["id_usuario"])
            )
            auditoria.registrar(conexao, "bloqueio" if bloqueio else "login_falhou", "acesso", email,
                                depois={"tentativas": MAX_TENTATIVAS if bloqueio else tentativas},
                                usuario={"id": usuario["id_usuario"], "nome": usuario["nome"]})
        if bloqueio:
            raise _erro(f"Muitas tentativas erradas. O acesso foi bloqueado por {MINUTOS_BLOQUEIO} minutos.", 423)
        restantes = MAX_TENTATIVAS - tentativas
        raise _erro("E-mail ou senha incorretos." + (f" Restam {restantes} tentativa(s)." if restantes <= 2 else ""), 401)

    with conexao:
        conexao.execute(
            "UPDATE usuarios SET tentativas_falhas = 0, bloqueado_ate = NULL, ultimo_login = ? WHERE id_usuario = ?",
            (momento, usuario["id_usuario"])
        )
        auditoria.registrar(conexao, "login", "acesso", email, usuario={"id": usuario["id_usuario"], "nome": usuario["nome"]})

    return buscar_usuario(conexao, usuario["id_usuario"])


# ==========================================
# ALTERAÇÕES
# ==========================================

def criar_usuario(conexao, nome, email, senha, perfil, deve_trocar=True):
    nome, email = str(nome or "").strip(), str(email or "").strip().lower()

    if not nome or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise _erro("Informe nome e e-mail válidos.")
    if perfil not in PERFIS:
        raise _erro("Perfil deve ser admin ou operador.")
    validar_senha(senha, nome, email)
    if conexao.execute("SELECT 1 FROM usuarios WHERE lower(email) = ?", (email,)).fetchone():
        raise _erro("Já existe um usuário com este e-mail.", 409)

    with conexao:
        conexao.execute(
            """INSERT INTO usuarios (nome, email, senha_hash, perfil, criado_em, deve_trocar_senha)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (nome, email, generate_password_hash(senha), perfil, agora(), 1 if deve_trocar else 0)
        )
        criado = conexao.execute("SELECT id_usuario FROM usuarios WHERE lower(email) = ?", (email,)).fetchone()
        auditoria.registrar(conexao, "criar", "usuario", criado[0], depois={"nome": nome, "email": email, "perfil": perfil})

    return buscar_usuario(conexao, criado[0])


def _definir_senha(conexao, id_usuario, nova_senha, deve_trocar):
    conexao.execute(
        """UPDATE usuarios SET senha_hash = ?, deve_trocar_senha = ?, tentativas_falhas = 0, bloqueado_ate = NULL,
               versao_token = versao_token + 1
           WHERE id_usuario = ?""",
        (generate_password_hash(nova_senha), 1 if deve_trocar else 0, id_usuario)
    )


def trocar_senha(conexao, id_usuario, senha_atual, nova_senha):
    usuario = _linha(conexao, id_usuario)

    if usuario is None or not check_password_hash(usuario["senha_hash"], str(senha_atual or "")):
        raise _erro("Senha atual incorreta.", 403)
    if check_password_hash(usuario["senha_hash"], str(nova_senha or "")):
        raise _erro("A nova senha precisa ser diferente da atual.")
    validar_senha(nova_senha, usuario["nome"], usuario["email"])

    with conexao:
        _definir_senha(conexao, id_usuario, nova_senha, deve_trocar=False)
        auditoria.registrar(conexao, "trocar_senha", "usuario", id_usuario)

    return buscar_usuario(conexao, id_usuario)


def redefinir_senha_por_admin(conexao, id_usuario):
    """Gera uma senha temporária (mostrada uma única vez) e exige troca no próximo acesso."""
    usuario = _linha(conexao, id_usuario)
    if usuario is None:
        raise _erro("Usuário não encontrado.", 404)
    temporaria = senha_temporaria()
    with conexao:
        _definir_senha(conexao, id_usuario, temporaria, deve_trocar=True)
        auditoria.registrar(conexao, "redefinir_senha", "usuario", id_usuario)
    return temporaria


def redefinir_senha_com_token(conexao, id_usuario, versao_token, nova_senha):
    usuario = _linha(conexao, id_usuario)
    if usuario is None or not usuario["ativo"] or usuario["versao_token"] != versao_token:
        raise _erro("Este link de redefinição é inválido ou já foi usado. Peça um novo.", 400)
    validar_senha(nova_senha, usuario["nome"], usuario["email"])
    with conexao:
        _definir_senha(conexao, id_usuario, nova_senha, deve_trocar=False)
        auditoria.registrar(conexao, "redefinir_senha_email", "usuario", id_usuario,
                            usuario={"id": id_usuario, "nome": usuario["nome"]})
    return buscar_usuario(conexao, id_usuario)


def usuario_por_email(conexao, email):
    linha = conexao.execute(
        "SELECT * FROM usuarios WHERE lower(email) = ? AND ativo = 1", (str(email or "").strip().lower(),)
    ).fetchone()
    return _publico(linha) if linha else None


def _admins_ativos(conexao):
    return conexao.execute("SELECT COUNT(*) FROM usuarios WHERE perfil = 'admin' AND ativo = 1").fetchone()[0]


def atualizar_usuario(conexao, id_usuario, dados, quem_altera):
    """Admin altera nome, perfil ou ativo. Ninguém se rebaixa/desativa, e sempre sobra um admin ativo."""
    usuario = _linha(conexao, id_usuario)
    if usuario is None:
        raise _erro("Usuário não encontrado.", 404)

    novo = {
        "nome": str(dados.get("nome", usuario["nome"]) or "").strip() or usuario["nome"],
        "perfil": dados.get("perfil", usuario["perfil"]),
        "ativo": 1 if dados.get("ativo", bool(usuario["ativo"])) else 0,
    }
    if novo["perfil"] not in PERFIS:
        raise _erro("Perfil deve ser admin ou operador.")
    if id_usuario == quem_altera and (novo["perfil"] != usuario["perfil"] or not novo["ativo"]):
        raise _erro("Você não pode mudar o próprio perfil nem se desativar.", 409)
    deixa_de_ser_admin = usuario["perfil"] == "admin" and usuario["ativo"] and (novo["perfil"] != "admin" or not novo["ativo"])
    if deixa_de_ser_admin and _admins_ativos(conexao) <= 1:
        raise _erro("É preciso manter pelo menos um administrador ativo.", 409)

    antes = {"nome": usuario["nome"], "perfil": usuario["perfil"], "ativo": usuario["ativo"]}
    antes_dif, depois_dif = auditoria.diferencas(antes, novo)
    if not depois_dif:
        return buscar_usuario(conexao, id_usuario, incluir_inativos=True)

    with conexao:
        # Mudar perfil ou desativar derruba as sessões abertas
        derrubar = novo["perfil"] != usuario["perfil"] or not novo["ativo"]
        conexao.execute(
            f"""UPDATE usuarios SET nome = ?, perfil = ?, ativo = ?
                   {", versao_token = versao_token + 1" if derrubar else ""}
               WHERE id_usuario = ?""",
            (novo["nome"], novo["perfil"], novo["ativo"], id_usuario)
        )
        auditoria.registrar(conexao, "editar", "usuario", id_usuario, antes_dif, depois_dif)

    return buscar_usuario(conexao, id_usuario, incluir_inativos=True)


def anonimizar_usuario(conexao, id_usuario, quem_altera):
    """LGPD: remove nome e e-mail de um ex-usuário e desativa a conta (o histórico operacional é mantido)."""
    usuario = _linha(conexao, id_usuario)
    if usuario is None:
        raise _erro("Usuário não encontrado.", 404)
    if id_usuario == quem_altera:
        raise _erro("Você não pode anonimizar a própria conta.", 409)
    if usuario["perfil"] == "admin" and usuario["ativo"] and _admins_ativos(conexao) <= 1:
        raise _erro("É preciso manter pelo menos um administrador ativo.", 409)
    with conexao:
        conexao.execute(
            """UPDATE usuarios SET nome = ?, email = ?, senha_hash = ?, ativo = 0, versao_token = versao_token + 1
               WHERE id_usuario = ?""",
            (f"Usuário removido #{id_usuario}", f"removido-{id_usuario}@anonimo.invalid",
             generate_password_hash(secrets.token_hex(16)), id_usuario)
        )
        auditoria.registrar(conexao, "anonimizar", "usuario", id_usuario)
    return buscar_usuario(conexao, id_usuario, incluir_inativos=True)


def encerrar_sessoes(conexao, id_usuario):
    with conexao:
        conexao.execute("UPDATE usuarios SET versao_token = versao_token + 1 WHERE id_usuario = ?", (id_usuario,))
        auditoria.registrar(conexao, "encerrar_sessoes", "usuario", id_usuario)
    return buscar_usuario(conexao, id_usuario)
