package br.com.smartstock.compras.pedidos;

import java.math.BigDecimal;

public record ItemPedido(
        String idPedido,
        String sku,
        int quantidade,
        BigDecimal custoUnitarioBrl,
        String produto,
        String unidade,
        int estoqueAtual,
        int estoqueMaximo,
        BigDecimal totalBrl) {
}
