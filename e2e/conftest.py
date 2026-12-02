# Testes de ponta a ponta: sobem o servidor de verdade e usam um navegador (Playwright).
#   pip install -r e2e/requirements.txt && python -m playwright install chromium
#   python -m pytest e2e -q
# CHROME_PATH=/usr/bin/google-chrome usa um Chrome já instalado no lugar do Chromium do Playwright.

import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[1]


def _porta_livre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def url(tmp_path_factory):
    porta = _porta_livre()
    env = {
        **os.environ,
        "PORTA": str(porta),
        "DB_PATH": str(tmp_path_factory.mktemp("banco") / "e2e.db"),
        "SECRET_KEY": "chave-dos-testes-e2e-com-mais-de-32-caracteres",
        "EXIGIR_TROCA_SENHA_INICIAL": "false",
        "BACKUP_AUTOMATICO": "false",
        "USAR_IA": "false",
    }
    processo = subprocess.Popen([sys.executable, "server.py"], cwd=RAIZ / "ai", env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{porta}"
    for _ in range(60):
        try:
            urllib.request.urlopen(base + "/api/status", timeout=1)
            break
        except OSError:
            time.sleep(0.5)
    else:
        processo.kill()
        raise RuntimeError("O servidor não subiu para os testes e2e.")
    yield base
    processo.terminate()
    processo.wait(10)


@pytest.fixture(scope="session")
def navegador():
    with sync_playwright() as p:
        opcoes = {"executable_path": os.environ["CHROME_PATH"], "args": ["--no-sandbox"]} if os.getenv("CHROME_PATH") else {}
        browser = p.chromium.launch(**opcoes)
        yield browser
        browser.close()


@pytest.fixture
def pagina(navegador):
    contexto = navegador.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True, locale="pt-BR")
    pagina = contexto.new_page()
    pagina.erros = []
    pagina.on("pageerror", lambda erro: pagina.erros.append(str(erro)))
    pagina.on("dialog", lambda dialogo: dialogo.accept())
    yield pagina
    contexto.close()


def entrar(pagina, url, email="admin@smartstock.com", senha="123456"):
    pagina.goto(url + "/login.html")
    pagina.fill("#email", email)
    pagina.fill("#password", senha)
    pagina.click("#login-form button[type=submit]")
    pagina.wait_for_url("**/index.html")
    pagina.wait_for_load_state("networkidle")


def abrir(pagina, url, caminho):
    """Abre a tela e espera os dados carregarem (os botões só funcionam depois disso)."""
    pagina.goto(url + caminho)
    pagina.wait_for_load_state("networkidle")
