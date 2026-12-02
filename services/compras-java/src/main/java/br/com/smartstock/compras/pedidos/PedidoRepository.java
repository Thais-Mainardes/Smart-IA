package br.com.smartstock.compras.pedidos;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import java.util.stream.Collectors;

import br.com.smartstock.compras.comum.Relogio;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

/**
 * Acesso às tabelas pedidos_compra e itens_pedido.
 *
 * <p>SQL portátil entre SQLite e Oracle: sem LIMIT, sem "AS" em apelidos de tabela,
 * próximos códigos calculados com MAX.</p>
 */
@Repository
public class PedidoRepository {

    private static final String SQL_PEDIDO = """
            SELECT pc.id_pedido, pc.id_fornecedor, pc.status, pc.criado_em, pc.criado_por, pc.enviado_em,
                   pc.recebido_em, pc.recebido_por, pc.observacao,
                   f.razao_social, f.cnpj, f.email, f.contato_principal, f.telefone, f.lead_time_dias
            FROM pedidos_compra pc
            JOIN fornecedores f ON f.id_fornecedor = pc.id_fornecedor
            """;

    private final JdbcClient jdbc;
    private final Relogio relogio;

    public PedidoRepository(JdbcClient jdbc, Relogio relogio) {
        this.jdbc = jdbc;
        this.relogio = relogio;
    }

    public List<Pedido> listar() {
        return jdbc.sql(SQL_PEDIDO + " ORDER BY pc.criado_em DESC, pc.id_pedido DESC")
                .query(PedidoRepository::pedido)
                .list()
                .stream()
                .map(p -> p.comItens(itens(p.idPedido())))
                .toList();
    }

    public Optional<Pedido> buscar(String idPedido) {
        return jdbc.sql(SQL_PEDIDO + " WHERE pc.id_pedido = :id")
                .param("id", idPedido)
                .query(PedidoRepository::pedido)
                .optional()
                .map(p -> p.comItens(itens(p.idPedido())));
    }

    public List<ItemPedido> itens(String idPedido) {
        return jdbc.sql("""
                        SELECT i.id_pedido, i.sku, i.quantidade, i.custo_unitario_brl,
                               p.produto, p.unidade, p.estoque_atual, p.estoque_maximo
                        FROM itens_pedido i
                        JOIN produtos p ON p.sku = i.sku
                        WHERE i.id_pedido = :id
                        ORDER BY p.produto
                        """)
                .param("id", idPedido)
                .query((rs, n) -> {
                    var custo = rs.getBigDecimal("custo_unitario_brl").setScale(2, RoundingMode.HALF_UP);
                    int quantidade = rs.getInt("quantidade");
                    return new ItemPedido(rs.getString("id_pedido"), rs.getString("sku"), quantidade, custo,
                            rs.getString("produto"), rs.getString("unidade"), rs.getInt("estoque_atual"),
                            rs.getInt("estoque_maximo"),
                            custo.multiply(BigDecimal.valueOf(quantidade)).setScale(2, RoundingMode.HALF_UP));
                })
                .list();
    }

    /** SKUs que já estão em pedidos abertos ou enviados (não entram nas sugestões). */
    public Set<String> skusEmAndamento() {
        return jdbc.sql("""
                        SELECT i.sku FROM itens_pedido i
                        JOIN pedidos_compra pc ON pc.id_pedido = i.id_pedido
                        WHERE pc.status IN ('Aberto', 'Enviado')
                        """)
                .query(String.class)
                .list()
                .stream()
                .collect(Collectors.toSet());
    }

    public boolean fornecedorExiste(String idFornecedor) {
        return jdbc.sql("SELECT COUNT(*) FROM fornecedores WHERE id_fornecedor = :id")
                .param("id", idFornecedor)
                .query(Integer.class)
                .single() > 0;
    }

    public Optional<BigDecimal> custoDoProduto(String sku) {
        return jdbc.sql("SELECT custo_unitario_brl FROM produtos WHERE sku = :sku")
                .param("sku", sku)
                .query(BigDecimal.class)
                .optional();
    }

    public String proximoId() {
        String ultimo = jdbc.sql("SELECT MAX(id_pedido) FROM pedidos_compra WHERE id_pedido LIKE 'PC-%'")
                .query(String.class)
                .optional()
                .orElse(null);
        int numero = ultimo == null ? 1 : Integer.parseInt(ultimo.substring(3)) + 1;
        return "PC-%04d".formatted(numero);
    }

    public void inserir(String idPedido, String idFornecedor, String usuario, String observacao) {
        jdbc.sql("""
                        INSERT INTO pedidos_compra (id_pedido, id_fornecedor, status, criado_em, criado_por, observacao)
                        VALUES (:id, :fornecedor, 'Aberto', :agora, :usuario, :observacao)
                        """)
                .param("id", idPedido)
                .param("fornecedor", idFornecedor)
                .param("agora", relogio.agora())
                .param("usuario", usuario)
                .param("observacao", observacao)
                .update();
    }

    public void inserirItem(String idPedido, String sku, int quantidade, BigDecimal custo) {
        jdbc.sql("""
                        INSERT INTO itens_pedido (id_pedido, sku, quantidade, custo_unitario_brl)
                        VALUES (:id, :sku, :quantidade, :custo)
                        """)
                .param("id", idPedido)
                .param("sku", sku)
                .param("quantidade", quantidade)
                .param("custo", custo)
                .update();
    }

    public void marcarEnviado(String idPedido) {
        jdbc.sql("UPDATE pedidos_compra SET status = 'Enviado', enviado_em = :agora WHERE id_pedido = :id")
                .param("agora", relogio.agora())
                .param("id", idPedido)
                .update();
    }

    public void marcarCancelado(String idPedido) {
        jdbc.sql("UPDATE pedidos_compra SET status = 'Cancelado' WHERE id_pedido = :id")
                .param("id", idPedido)
                .update();
    }

    public void marcarRecebido(String idPedido, String usuario) {
        jdbc.sql("UPDATE pedidos_compra SET status = 'Recebido', recebido_em = :agora, recebido_por = :usuario WHERE id_pedido = :id")
                .param("agora", relogio.agora())
                .param("usuario", usuario)
                .param("id", idPedido)
                .update();
    }

    private static Pedido pedido(ResultSet rs, int linha) throws SQLException {
        Integer prazo = rs.getObject("lead_time_dias") == null ? null : rs.getInt("lead_time_dias");
        return new Pedido(
                rs.getString("id_pedido"), rs.getString("id_fornecedor"), rs.getString("status"),
                Relogio.ler(rs, "criado_em"), rs.getString("criado_por"), Relogio.ler(rs, "enviado_em"),
                Relogio.ler(rs, "recebido_em"), rs.getString("recebido_por"), rs.getString("observacao"),
                rs.getString("razao_social"), rs.getString("cnpj"), rs.getString("email"),
                rs.getString("contato_principal"), rs.getString("telefone"), prazo,
                List.of(), 0, BigDecimal.ZERO);
    }
}
