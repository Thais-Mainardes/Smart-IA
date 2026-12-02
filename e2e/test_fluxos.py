# Os fluxos principais, clicando como uma pessoa faria.

import re

from openpyxl import load_workbook
from playwright.sync_api import expect

from conftest import abrir, entrar  # noqa: E402


def test_login_e_dashboard(pagina, url):
    pagina.goto(url + "/index.html")
    expect(pagina).to_have_url(re.compile(r"login\.html"))
    entrar(pagina, url)
    expect(pagina.locator("h1, h2").first).to_contain_text("estoque")
    expect(pagina.locator(".kpi-value").first).not_to_have_text("—")
    assert not pagina.erros


def test_senha_errada(pagina, url):
    pagina.goto(url + "/login.html")
    pagina.fill("#email", "admin@smartstock.com")
    pagina.fill("#password", "senha-errada")
    pagina.click("#login-form button[type=submit]")
    expect(pagina.locator("#login-message")).to_contain_text("incorretos")


def test_busca_global(pagina, url):
    entrar(pagina, url)
    pagina.keyboard.press("Control+k")
    expect(pagina.locator(".cmdk input")).to_be_focused()
    pagina.fill(".cmdk input", "nexus")
    item = pagina.locator(".cmdk-item", has_text="Nexus Redes e Telecom")
    expect(item).to_be_visible()
    pagina.keyboard.press("Enter")
    expect(pagina).to_have_url(re.compile(r"fornecedor\.html\?id=FOR-014"))
    expect(pagina.locator("#sup-name")).to_have_text("Nexus Redes e Telecom")
    expect(pagina.locator("#sup-products tr")).to_have_count(14)


def test_notificacoes(pagina, url):
    entrar(pagina, url)
    pagina.click("[data-notificacoes]")
    expect(pagina.locator(".aviso").first).to_contain_text("sem estoque")


def test_registrar_movimentacao(pagina, url):
    entrar(pagina, url)
    abrir(pagina, url, "/movements.html?nova=1")
    expect(pagina.locator("#movement-modal")).to_be_visible()
    pagina.fill("#movement-product", "SKU-1002")
    pagina.select_option("#movement-kind", label="Entrada (Compra)")
    pagina.fill("#movement-quantity", "7")
    pagina.click("#movement-form button[type=submit]")
    expect(pagina.locator(".toast")).to_be_visible()
    abrir(pagina, url, "/product.html?code=SKU-1002")
    expect(pagina.locator("#product-movements tr").first).to_contain_text("+7")


def test_compra_ponta_a_ponta(pagina, url):
    entrar(pagina, url)
    abrir(pagina, url, "/compras.html")
    pagina.locator("[data-generate]").first.click()
    expect(pagina.locator("#orders tr.order-row")).to_have_count(1)
    pagina.locator("[data-action=enviar]").first.click()
    expect(pagina.locator("#orders .status").first).to_have_text("Enviado")
    with pagina.expect_download() as download:
        pagina.locator("[data-download=pdf]").first.click()
    assert download.value.suggested_filename.endswith(".pdf")
    pagina.locator("[data-action=receber]").first.click()
    expect(pagina.locator("#orders .status").first).to_have_text("Recebido")


def test_exportar_e_importar_planilha(pagina, url, tmp_path):
    entrar(pagina, url)
    abrir(pagina, url, "/products.html")
    with pagina.expect_download() as download:
        pagina.click("#export-products")
    arquivo = tmp_path / "produtos.xlsx"
    download.value.save_as(arquivo)
    planilha = load_workbook(arquivo)
    planilha["Produtos"]["I2"] = 701.5
    planilha.save(arquivo)

    pagina.click("#import-products")
    pagina.set_input_files("#import-file", str(arquivo))
    pagina.click("#import-submit")
    expect(pagina.locator(".import-summary")).to_contain_text("Tudo certo")
    pagina.click("#import-submit")
    expect(pagina.locator(".toast")).to_contain_text("importada")


def test_operador_nao_ve_administracao(pagina, url):
    entrar(pagina, url, "operador@smartstock.com")
    abrir(pagina, url, "/products.html")
    expect(pagina.locator("#add-product")).to_be_hidden()
    expect(pagina.locator("#import-products")).to_be_hidden()
    expect(pagina.locator("a[href='auditoria.html']")).to_be_hidden()


def test_smart_ai_responde(pagina, url):
    entrar(pagina, url)
    pagina.keyboard.press("Control+j")
    expect(pagina.locator("#ai-panel")).to_be_visible()
    pagina.fill("#ai-input", "o que está acabando?")
    pagina.press("#ai-input", "Enter")
    expect(pagina.locator(".ai-message.ai-bot").last).to_contain_text("Crítico", timeout=15000)
