
from app.core.assistant import responder


def test_resposta_saudacao():
    assert responder("oi") == "Olá! Como posso ajudar você?"


def test_resposta_outras_saudacoes():
    assert responder("bom dia") == "Olá! Como posso ajudar você?"
    assert responder("boa tarde") == "Olá! Como posso ajudar você?"
    assert responder("boa noite") == "Olá! Como posso ajudar você?"


def test_resposta_nome():
    assert responder("qual seu nome?") == "Meu nome é Smart AI Assistant!"


def test_resposta_como_esta():
    assert responder("tudo bem?") == "Estou funcionando perfeitamente! E você?"


def test_resposta_ajuda():
    assert responder("preciso de ajuda") == (
        "Posso conversar com você e ajudar com perguntas simples."
    )


def test_resposta_rotina():
    assert responder("quero organizar minha rotina") == (
        "Posso ajudar você a organizar sua rotina!"
    )


def test_resposta_obrigado():
    assert responder("obrigada") == "Por nada! Estou aqui para ajudar."


def test_resposta_desconhecida():
    assert responder("quero viajar para marte") == (
        "Ainda estou aprendendo. Pode perguntar outra coisa?"
    )


def test_ignora_letras_maiusculas():
    assert responder("OI") == "Olá! Como posso ajudar você?"


def test_ignora_espacos_extras():
    assert responder("   oi   ") == "Olá! Como posso ajudar você?"
