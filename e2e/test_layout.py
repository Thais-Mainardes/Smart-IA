# Layout: celular de verdade, ordenação de colunas e telas vazias.

import pytest
from playwright.sync_api import expect

from conftest import abrir, entrar  # noqa: E402

TELAS = ["/index.html", "/products.html", "/movements.html", "/compras.html", "/suppliers.html",
         "/fornecedor.html?id=FOR-014", "/relatorios.html", "/product.html?code=SKU-1001",
         "/auditoria.html", "/conta.html"]


@pytest.fixture
def celular(navegador):
    contexto = navegador.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    pagina = contexto.new_page()
    yield pagina
    contexto.close()


def test_nenhuma_tela_estoura_a_largura_do_celular(celular, url):
    entrar(celular, url)
    largas = []
    for tela in TELAS:
        abrir(celular, url, tela)
        largura = celular.evaluate("document.documentElement.scrollWidth")
        if largura > 390:
            largas.append(f"{tela}: {largura}px")
    assert not largas, "Telas mais largas que o celular: " + ", ".join(largas)


def test_menu_inferior_e_menu_mais(celular, url):
    entrar(celular, url)
    abas = celular.locator(".dash-tabbar")
    expect(abas).to_be_visible()
    assert abas.bounding_box()["y"] > 700          # fica embaixo da tela
    expect(celular.locator(".dash-sidebar .dash-nav")).to_be_hidden()

    celular.click(".dash-tabbar [data-menu]")
    expect(celular.locator(".dash-sidebar .dash-nav a[href='relatorios.html']")).to_be_visible()
    celular.click(".dash-sidebar .dash-nav a[href='relatorios.html']")
    celular.wait_for_url("**/relatorios.html")


def test_tabela_vira_cartoes_no_celular(celular, url):
    entrar(celular, url)
    abrir(celular, url, "/products.html")
    expect(celular.locator(".data-table thead")).to_be_hidden()
    rotulo = celular.locator("#product-list tr").first.locator("td[data-label='Estoque']")
    expect(rotulo).to_be_visible()
    # Filtros recolhidos atrás de um botão
    expect(celular.locator("#filter-category")).to_be_hidden()
    celular.click(".toolbar-toggle")
    expect(celular.locator("#filter-category")).to_be_visible()


def test_ordenar_por_coluna(pagina, url):
    entrar(pagina, url)
    abrir(pagina, url, "/products.html")
    estoque = pagina.locator("th.is-sortable .th-sort", has_text="Estoque")
    estoque.click()
    estoque.click()   # decrescente
    expect(pagina.locator("th[aria-sort='descending']")).to_have_count(1)
    valores = pagina.locator("#product-list tr td:nth-child(3) strong").all_inner_texts()[:5]
    numeros = [int(v.replace(".", "")) for v in valores]
    assert numeros == sorted(numeros, reverse=True)


def test_tela_vazia_com_limpar_filtros(pagina, url):
    entrar(pagina, url)
    abrir(pagina, url, "/products.html")
    pagina.fill("#product-search", "nada-com-esse-nome")
    expect(pagina.locator(".empty-state")).to_contain_text("Nenhum produto encontrado")
    pagina.click("[data-limpar-filtros]")
    expect(pagina.locator("#product-count")).to_contain_text("150 de 150")


def test_para_hoje_no_dashboard(pagina, url):
    entrar(pagina, url)
    expect(pagina.locator("#hoje")).to_be_visible()
    expect(pagina.locator("#hoje-parado")).to_contain_text("R$")


def test_foto_do_produto(pagina, url, tmp_path):
    from PIL import Image
    arquivo = tmp_path / "foto.jpg"
    Image.new("RGB", (800, 600), (40, 90, 200)).save(arquivo)

    entrar(pagina, url)
    abrir(pagina, url, "/product.html?code=SKU-1010")
    expect(pagina.locator("#product-photo .thumb-empty")).to_be_visible()      # ícone da categoria
    pagina.set_input_files("[data-photo-input]", str(arquivo))
    expect(pagina.locator("#product-photo img")).to_be_visible()
    expect(pagina.locator("[data-photo-remove]")).to_be_visible()

    # A miniatura aparece na lista e na busca
    abrir(pagina, url, "/products.html")
    pagina.fill("#product-search", "SKU-1010")
    expect(pagina.locator("#product-list .thumb img")).to_have_count(1)
    pagina.keyboard.press("Control+k")
    pagina.fill(".cmdk input", "SKU-1010")
    expect(pagina.locator(".cmdk-item .thumb img").first).to_be_visible()
