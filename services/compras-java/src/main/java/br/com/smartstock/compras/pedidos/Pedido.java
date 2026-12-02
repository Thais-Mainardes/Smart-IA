package br.com.smartstock.compras.pedidos;

import java.math.BigDecimal;
import java.util.List;

/** Pedido de compra com os dados do fornecedor e os itens. Sai em JSON snake_case. */
public record Pedido(
        String idPedido,
        String idFornecedor,
        String status,
        String criadoEm,
        String criadoPor,
        String enviadoEm,
        String recebidoEm,
        String recebidoPor,
        String observacao,
        String fornecedor,
        String cnpj,
        String emailFornecedor,
        String contatoPrincipal,
        String telefone,
        Integer leadTimeDias,
        List<ItemPedido> itens,
        int totalItens,
        BigDecimal totalBrl) {

    public Pedido comItens(List<ItemPedido> novosItens) {
        BigDecimal total = novosItens.stream().map(ItemPedido::totalBrl).reduce(BigDecimal.ZERO, BigDecimal::add);
        return new Pedido(idPedido, idFornecedor, status, criadoEm, criadoPor, enviadoEm, recebidoEm, recebidoPor,
                observacao, fornecedor, cnpj, emailFornecedor, contatoPrincipal, telefone, leadTimeDias,
                novosItens, novosItens.size(), total);
    }

    public boolean emAndamento() {
        return "Aberto".equals(status) || "Enviado".equals(status);
    }
}
