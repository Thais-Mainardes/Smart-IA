# ==========================================
# SMART STOCK MANAGER — inicialização em um clique
# ==========================================
#
# Chamado pelo INICIAR.bat (Windows) ou iniciar.sh (Mac/Linux):
#   1. cria o .env a partir do .env.example, com uma SECRET_KEY nova
#   2. se o sistema já estiver aberto, só abre o navegador
#   3. senão, liga o servidor e abre o navegador quando ele responder

import os
import re
import runpy
import secrets
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

PASTA = Path(__file__).resolve().parent
PORTA = int(os.getenv("PORTA", os.getenv("PORT", "5000")))
ENDERECO = f"http://127.0.0.1:{PORTA}"


def preparar_env():
    env = PASTA / ".env"
    exemplo = PASTA / ".env.example"

    if not env.exists():
        env.write_text(exemplo.read_text(encoding="utf-8"), encoding="utf-8")

    texto = env.read_text(encoding="utf-8")
    if not re.search(r"(?m)^SECRET_KEY=\S{32,}", texto):
        chave = f"SECRET_KEY={secrets.token_hex(32)}"
        if re.search(r"(?m)^SECRET_KEY=.*$", texto):
            texto = re.sub(r"(?m)^SECRET_KEY=.*$", chave, texto)
        else:
            texto = texto.rstrip("\n") + f"\n{chave}\n"
        env.write_text(texto, encoding="utf-8")


def porta_ocupada():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", PORTA)) == 0


def abrir_navegador_quando_pronto():
    for _ in range(60):
        if porta_ocupada():
            webbrowser.open(ENDERECO)
            return
        time.sleep(0.5)


def main():
    os.chdir(PASTA)
    preparar_env()

    if porta_ocupada():
        print(f"\n  O Smart Stock já está ligado. Abrindo {ENDERECO} ...")
        webbrowser.open(ENDERECO)
        return

    print("\n  ==============================================")
    print("   Smart Stock Manager")
    print(f"   Abrindo {ENDERECO} no navegador...")
    print("   Para desligar, feche esta janela.")
    print("  ==============================================")

    if "--sem-navegador" not in sys.argv:
        threading.Thread(target=abrir_navegador_quando_pronto, daemon=True).start()

    sys.argv = [str(PASTA / "server.py")]
    runpy.run_path(str(PASTA / "server.py"), run_name="__main__")


if __name__ == "__main__":
    main()
