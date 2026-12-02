package br.com.smartstock.compras.pedidos;

import java.math.BigDecimal;
import java.math.RoundingMode;

import br.com.smartstock.compras.comum.ErroDeNegocio;
import br.com.smartstock.compras.comum.Relogio;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

/**
 * Lança no estoque as entradas de um pedido recebido.
 * Mesmas regras do restante do sistema: movimentação "Entrada (Compra)" pelo custo
 * e status do produto recalculado (verde, âmbar, vermelho).
 */
@Repository
public class EstoqueRepository {

    static final double LIMITE_CRITICO = 0.35;

    private final JdbcClient jdbc;
    private final Relogio relogio;

    public EstoqueRepository(JdbcClient jdbc, Relogio relogio) {
        this.jdbc = jdbc;
        this.relogio = relogio;
    }

    /** Mesma regra da view vw_dashboard_kpis. */
    public static String statusEstoque(int atual, int minimo) {
        if (atual <= 0) {
            return "Vermelho (Sem Estoque)";
        }
        if (atual <= minimo * LIMITE_CRITICO) {
            return "Vermelho (Crítico)";
        }
        if (atual <= minimo) {
            return "Âmbar (Estoque Baixo)";
        }
        return "Verde (Normal)";
    }

    record Produto(String sku, String unidade, int estoqueAtual, int estoqueMinimo, BigDecimal custo) {
    }

    public void registrarEntrada(String sku, int quantidade, String documento, String parceiro, String responsavel) {
        Produto produto = jdbc.sql("""
                        SELECT sku, unidade, estoque_atual, estoque_minimo, custo_unitario_brl
                        FROM produtos WHERE sku = :sku
                        """)
                .param("sku", sku)
                .query((rs, n) -> new Produto(rs.getString("sku"), rs.getString("unidade"), rs.getInt("estoque_atual"),
                        rs.getInt("estoque_minimo"), rs.getBigDecimal("custo_unitario_brl")))
                .optional()
                .orElseThrow(() -> new ErroDeNegocio("Produto " + sku + " não encontrado.", HttpStatus.NOT_FOUND));

        BigDecimal custo = produto.custo().setScale(2, RoundingMode.HALF_UP);
        int novoEstoque = produto.estoqueAtual() + quantidade;

        jdbc.sql("""
                        INSERT INTO movimentacoes (id_movimentacao, data_hora, tipo_movimentacao, sku, quantidade, unidade,
                            valor_unitario_brl, valor_total_brl, documento_ref, parceiro_origem_destino, responsavel)
                        VALUES (:id, :agora, 'Entrada (Compra)', :sku, :quantidade, :unidade,
                            :valor, :total, :documento, :parceiro, :responsavel)
                        """)
                .param("id", proximoIdMovimentacao())
                .param("agora", relogio.agora())
                .param("sku", sku)
                .param("quantidade", quantidade)
                .param("unidade", produto.unidade())
                .param("valor", custo)
                .param("total", custo.multiply(BigDecimal.valueOf(quantidade)).setScale(2, RoundingMode.HALF_UP))
                .param("documento", documento)
                .param("parceiro", parceiro)
                .param("responsavel", responsavel)
                .update();

        jdbc.sql("UPDATE produtos SET estoque_atual = :estoque, status_estoque = :status WHERE sku = :sku")
                .param("estoque", novoEstoque)
                .param("status", statusEstoque(novoEstoque, produto.estoqueMinimo()))
                .param("sku", sku)
                .update();
    }

    String proximoIdMovimentacao() {
        String ultimo = jdbc.sql("SELECT MAX(id_movimentacao) FROM movimentacoes WHERE id_movimentacao LIKE 'MOV-%'")
                .query(String.class)
                .optional()
                .orElse(null);
        int numero = ultimo == null ? 1 : Integer.parseInt(ultimo.substring(4)) + 1;
        return "MOV-%05d".formatted(numero);
    }
}
