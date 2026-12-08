# ==========================================
# SMART STOCK MANAGER — fotos dos produtos
# ==========================================
#
# Cada produto pode ter uma foto. Ao receber, o servidor:
#   - confere que é mesmo uma imagem (JPEG, PNG, WebP ou GIF) e de tamanho razoável;
#   - acerta a rotação das fotos de celular (EXIF) e descarta os metadados (GPS etc.);
#   - gera duas versões em WebP: a foto (até 900 px) e a miniatura quadrada (200 px).
# As duas ficam no banco; a "versao" muda a cada troca e entra na URL (cache seguro).

import base64
import io
from datetime import datetime

from PIL import Image, ImageOps, UnidentifiedImageError

from app.database import auditoria
from app.database.stock_db import ErroDeNegocio

LIMITE_BYTES = 8 * 1024 * 1024
FORMATOS = {"JPEG", "PNG", "WEBP", "GIF", "MPO"}
LADO_FOTO = 900
LADO_MINIATURA = 200

Image.MAX_IMAGE_PIXELS = 40_000_000   # evita "bombas" de descompressão


def _webp(imagem, qualidade):
    saida = io.BytesIO()
    imagem.save(saida, "WEBP", quality=qualidade, method=4)
    return saida.getvalue()


def processar(conteudo):
    """Valida e converte. Devolve (foto, miniatura, largura, altura) em bytes WebP."""
    if not conteudo:
        raise ErroDeNegocio("Envie a foto no campo 'imagem'.")
    if len(conteudo) > LIMITE_BYTES:
        raise ErroDeNegocio("A foto passa de 8 MB. Use uma imagem menor.")
    try:
        imagem = Image.open(io.BytesIO(conteudo))
        formato = imagem.format
        imagem.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ErroDeNegocio("Arquivo não reconhecido como imagem. Use JPG, PNG ou WebP.")
    if formato not in FORMATOS:
        raise ErroDeNegocio("Formato não aceito. Use JPG, PNG ou WebP.")
    if min(imagem.size) < 64:
        raise ErroDeNegocio("Imagem muito pequena (mínimo de 64 px).")

    imagem = ImageOps.exif_transpose(imagem)
    if imagem.mode in ("RGBA", "LA", "P"):
        imagem = imagem.convert("RGBA")
        fundo = Image.new("RGB", imagem.size, (255, 255, 255))
        fundo.paste(imagem, mask=imagem.getchannel("A"))
        imagem = fundo
    else:
        imagem = imagem.convert("RGB")

    foto = imagem.copy()
    foto.thumbnail((LADO_FOTO, LADO_FOTO), Image.LANCZOS)
    miniatura = ImageOps.fit(imagem, (LADO_MINIATURA, LADO_MINIATURA), Image.LANCZOS)
    return _webp(foto, 82), _webp(miniatura, 78), foto.width, foto.height


def salvar(conexao, sku, conteudo, usuario=None):
    if conexao.execute("SELECT 1 FROM produtos WHERE sku = ?", (sku,)).fetchone() is None:
        raise ErroDeNegocio("Produto não encontrado.", 404)
    foto, miniatura, largura, altura = processar(conteudo)
    agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    atual = conexao.execute("SELECT versao FROM produto_imagens WHERE sku = ?", (sku,)).fetchone()
    versao = (atual["versao"] + 1) if atual else 1
    valores = (base64.b64encode(foto).decode(), base64.b64encode(miniatura).decode(),
               largura, altura, versao, agora, usuario)
    with conexao:
        if atual:
            conexao.execute(
                "UPDATE produto_imagens SET tipo = 'image/webp', imagem = ?, miniatura = ?, largura = ?, altura = ?,"
                " versao = ?, atualizado_em = ?, atualizado_por = ? WHERE sku = ?", valores + (sku,))
        else:
            conexao.execute(
                "INSERT INTO produto_imagens (tipo, imagem, miniatura, largura, altura, versao, atualizado_em, atualizado_por, sku)"
                " VALUES ('image/webp', ?, ?, ?, ?, ?, ?, ?, ?)", valores + (sku,))
        auditoria.registrar(conexao, "foto", "produto", sku,
                            depois={"largura": largura, "altura": altura, "versao": versao,
                                    "tamanho_kb": round(len(foto) / 1024, 1)})
    return {"sku": sku, "versao": versao, "largura": largura, "altura": altura}


def remover(conexao, sku):
    with conexao:
        apagadas = conexao.execute("DELETE FROM produto_imagens WHERE sku = ?", (sku,)).rowcount
        if not apagadas:
            raise ErroDeNegocio("Este produto não tem foto.", 404)
        auditoria.registrar(conexao, "remover foto", "produto", sku)
    return True


def obter(conexao, sku, miniatura=False):
    """(bytes, tipo, versao) ou None."""
    coluna = "miniatura" if miniatura else "imagem"
    linha = conexao.execute(f"SELECT {coluna} AS dados, tipo, versao FROM produto_imagens WHERE sku = ?", (sku,)).fetchone()
    if linha is None:
        return None
    return base64.b64decode(linha["dados"]), linha["tipo"], linha["versao"]


def versoes(conexao):
    """{sku: versao} de todos os produtos com foto (vai junto com /api/dados)."""
    return {linha["sku"]: linha["versao"] for linha in conexao.execute("SELECT sku, versao FROM produto_imagens")}
