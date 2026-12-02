# ==========================================
# SMART STOCK MANAGER — envio de e-mail
# ==========================================
#
# Configure no .env para enviar de verdade:
#   SMTP_HOST, SMTP_PORTA (587), SMTP_USUARIO, SMTP_SENHA, SMTP_REMETENTE, SMTP_TLS (true)
# Sem SMTP_HOST, o e-mail não sai: é mostrado no terminal e salvo em ai/logs/emails/
# (útil para testar o "esqueci minha senha" no próprio computador).

import os
import smtplib
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

PASTA_EMAILS = Path(__file__).resolve().parents[2] / "logs" / "emails"

# Os testes leem os e-mails "enviados" daqui
ENVIADOS = []


def configurado():
    return bool(os.getenv("SMTP_HOST"))


def enviar(para, assunto, texto):
    remetente = os.getenv("SMTP_REMETENTE") or os.getenv("SMTP_USUARIO") or "smart-stock@localhost"
    mensagem = EmailMessage()
    mensagem["From"] = remetente
    mensagem["To"] = para
    mensagem["Subject"] = assunto
    mensagem.set_content(texto)
    ENVIADOS.append({"para": para, "assunto": assunto, "texto": texto})

    if not configurado():
        PASTA_EMAILS.mkdir(parents=True, exist_ok=True)
        arquivo = PASTA_EMAILS / f"{datetime.now():%Y%m%d-%H%M%S}-{para.replace('@', '_')}.txt"
        arquivo.write_text(f"Para: {para}\nAssunto: {assunto}\n\n{texto}\n", encoding="utf-8")
        print(f"\n  [e-mail não enviado: SMTP não configurado] Para {para} — {assunto}\n  {texto}\n")
        return False

    porta = int(os.getenv("SMTP_PORTA", "587"))
    with smtplib.SMTP(os.getenv("SMTP_HOST"), porta, timeout=15) as smtp:
        if os.getenv("SMTP_TLS", "true").lower() == "true":
            smtp.starttls()
        if os.getenv("SMTP_USUARIO"):
            smtp.login(os.getenv("SMTP_USUARIO"), os.getenv("SMTP_SENHA", ""))
        smtp.send_message(mensagem)
    return True
