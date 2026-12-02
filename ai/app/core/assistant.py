
def responder(mensagem):
    mensagem = mensagem.lower().strip()

    # Saudações
    saudacoes = ["oi", "olá", "ola", "e aí", "bom dia", "boa tarde", "boa noite"]

    if any(palavra in mensagem for palavra in saudacoes):
        return "Olá! Como posso ajudar você?"

    # Nome do assistente
    if "nome" in mensagem or "quem é você" in mensagem:
        return "Meu nome é Smart AI Assistant!"

    # Como está
    if "tudo bem" in mensagem or "como você está" in mensagem:
        return "Estou funcionando perfeitamente! E você?"

    # Ajuda
    if "ajuda" in mensagem or "o que você faz" in mensagem:
        return "Posso conversar com você e ajudar com perguntas simples."

    # Horário e rotina
    if "horário" in mensagem or "rotina" in mensagem:
        return "Posso ajudar você a organizar sua rotina!"

    # Despedida
    if "obrigado" in mensagem or "obrigada" in mensagem:
        return "Por nada! Estou aqui para ajudar."

    return "Ainda estou aprendendo. Pode perguntar outra coisa?"
