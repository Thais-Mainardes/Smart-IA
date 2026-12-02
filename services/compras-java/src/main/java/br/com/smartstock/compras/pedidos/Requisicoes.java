package br.com.smartstock.compras.pedidos;

import java.util.List;

/** Corpos aceitos pela API (JSON snake_case, como no restante do sistema). */
public final class Requisicoes {

    private Requisicoes() {
    }

    public record NovoItem(String sku, Integer quantidade) {
    }

    public record NovoPedido(String idFornecedor, List<NovoItem> itens, String observacao) {
    }

    public record GerarPedidos(List<String> fornecedores) {
    }
}
