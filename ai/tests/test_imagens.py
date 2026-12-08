# Fotos dos produtos: envio, conversão, cache e permissões.

import io

from PIL import Image

from tests.test_api import app_teste, cliente, operador  # noqa: F401  (fixtures)


def _foto(formato="PNG", tamanho=(1600, 1000), modo="RGBA", cor=(200, 30, 30, 255), exif_rotacao=None):
    imagem = Image.new(modo, tamanho, cor if modo == "RGBA" else cor[:3])
    saida = io.BytesIO()
    if exif_rotacao:
        exif = Image.Exif()
        exif[0x0112] = exif_rotacao
        imagem.save(saida, formato, exif=exif)
    else:
        imagem.save(saida, formato)
    return saida.getvalue()


def _enviar(cliente, sku, conteudo, nome="foto.png"):
    return cliente.put(f"/api/imagens/produtos/{sku}", data={"imagem": (io.BytesIO(conteudo), nome)},
                       content_type="multipart/form-data")


def test_enviar_converte_e_reduz(cliente):
    resposta = _enviar(cliente, "SKU-1001", _foto())
    assert resposta.status_code == 200
    assert resposta.get_json() == {"sku": "SKU-1001", "versao": 1, "largura": 900, "altura": 563}

    foto = cliente.get("/api/imagens/produtos/SKU-1001")
    assert foto.mimetype == "image/webp"
    assert Image.open(io.BytesIO(foto.data)).size == (900, 563)

    mini = cliente.get("/api/imagens/produtos/SKU-1001?tam=mini")
    assert Image.open(io.BytesIO(mini.data)).size == (200, 200)

    # Aparece junto com os dados das telas
    assert cliente.get("/api/dados").get_json()["imagens"] == {"SKU-1001": 1}
    assert cliente.get("/api/imagens/produtos").get_json() == {"SKU-1001": 1}


def test_trocar_a_foto_muda_a_versao_e_o_cache(cliente):
    _enviar(cliente, "SKU-1002", _foto())
    segunda = _enviar(cliente, "SKU-1002", _foto("JPEG", (800, 800), "RGB")).get_json()
    assert segunda["versao"] == 2

    com_versao = cliente.get("/api/imagens/produtos/SKU-1002?v=2")
    assert "immutable" in com_versao.headers["Cache-Control"]
    etag = com_versao.headers["ETag"]
    assert cliente.get("/api/imagens/produtos/SKU-1002?v=2", headers={"If-None-Match": etag}).status_code == 304
    assert cliente.get("/api/imagens/produtos/SKU-1002?v=1").headers["Cache-Control"] == "no-cache"


def test_foto_de_celular_deitada_e_corrigida(cliente):
    # EXIF 6 = girar 90°: 1200x800 vira 800x1200 (proporção em pé)
    resposta = _enviar(cliente, "SKU-1003", _foto("JPEG", (1200, 800), "RGB", exif_rotacao=6), "celular.jpg").get_json()
    assert resposta["altura"] > resposta["largura"]


def test_arquivos_invalidos(cliente):
    assert _enviar(cliente, "SKU-1001", b"nao sou imagem", "x.png").status_code == 400
    assert "pequena" in _enviar(cliente, "SKU-1001", _foto(tamanho=(20, 20))).get_json()["erro"]
    assert cliente.put("/api/imagens/produtos/SKU-1001", data={}, content_type="multipart/form-data").status_code == 400
    assert _enviar(cliente, "SKU-9999", _foto()).status_code == 404
    assert cliente.get("/api/imagens/produtos/SKU-1005").status_code == 404


def test_remover_e_permissoes(cliente, operador):
    _enviar(cliente, "SKU-1004", _foto())
    assert _enviar(operador, "SKU-1004", _foto()).status_code == 403
    assert operador.delete("/api/imagens/produtos/SKU-1004").status_code == 403
    # Qualquer um logado vê a foto (e o <img> nem precisa de login)
    assert operador.get("/api/imagens/produtos/SKU-1004").status_code == 200

    assert cliente.delete("/api/imagens/produtos/SKU-1004").status_code == 200
    assert cliente.get("/api/imagens/produtos/SKU-1004").status_code == 404
    assert cliente.delete("/api/imagens/produtos/SKU-1004").status_code == 404


def test_excluir_produto_apaga_a_foto(cliente):
    novo = cliente.post("/api/produtos", json={
        "produto": "Fita Crepe 48mm", "categoria": "Escritório & Papelaria", "unidade": "UN",
        "id_fornecedor_padrao": "FOR-001", "estoque_minimo": 5, "estoque_maximo": 50,
        "custo_unitario_brl": 4, "preco_venda_brl": 7, "estoque_atual": 0}).get_json()
    _enviar(cliente, novo["sku"], _foto())
    assert cliente.delete(f"/api/produtos/{novo['sku']}").status_code == 200
    assert cliente.get("/api/imagens/produtos").get_json() == {}


def test_auditoria_registra_a_foto(cliente):
    _enviar(cliente, "SKU-1006", _foto())
    eventos = cliente.get("/api/auditoria?entidade=produto").get_json()
    lista = eventos["itens"] if isinstance(eventos, dict) else eventos
    assert any(e["acao"] == "foto" and e["chave"] == "SKU-1006" for e in lista)
