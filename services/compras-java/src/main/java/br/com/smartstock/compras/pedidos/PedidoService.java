package br.com.smartstock.compras.pedidos;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import br.com.smartstock.compras.comum.Auditoria;
import br.com.smartstock.compras.comum.ErroDeNegocio;
import br.com.smartstock.compras.pedidos.Requisicoes.NovoItem;
import br.com.smartstock.compras.seguranca.Usuario;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Regras do ciclo de compra: Aberto → Enviado → Recebido (ou Cancelado). */
@Service
public class PedidoService {

    static final String OBSERVACAO_GERADO = "Gerado pela previsão de demanda (até o estoque máximo).";

    private final PedidoRepository pedidos;
    private final EstoqueRepository estoque;
    private final PrevisaoClient previsao;
    private final Auditoria auditoria;

    public PedidoService(PedidoRepository pedidos, EstoqueRepository estoque, PrevisaoClient previsao, Auditoria auditoria) {
        this.pedidos = pedidos;
        this.estoque = estoque;
        this.previsao = previsao;
        this.auditoria = auditoria;
    }

    public List<Pedido> listar() {
        return pedidos.listar();
    }

    public Pedido buscar(String idPedido) {
        return pedidos.buscar(idPedido)
                .orElseThrow(() -> new ErroDeNegocio("Pedido não encontrado.", HttpStatus.NOT_FOUND));
    }

    /** Itens que atingiram o ponto de pedido, agrupados por fornecedor (sem os que já estão em pedidos abertos). */
    public List<Map<String, Object>> sugestoes(String autorizacao) {
        Set<String> jaPedidos = pedidos.skusEmAndamento();
        Map<String, Map<String, Object>> grupos = new LinkedHashMap<>();

        for (Map<String, Object> item : previsao.itens(autorizacao)) {
            int sugerida = numero(item.get("quantidade_sugerida")).intValue();
            String sku = String.valueOf(item.get("sku"));
            if (sugerida <= 0 || jaPedidos.contains(sku)) {
                continue;
            }

            Map<String, Object> grupo = grupos.computeIfAbsent(String.valueOf(item.get("id_fornecedor")), id -> {
                Map<String, Object> novo = new LinkedHashMap<>();
                novo.put("id_fornecedor", id);
                novo.put("fornecedor", item.get("fornecedor"));
                novo.put("prazo_dias", item.get("prazo_dias"));
                novo.put("itens", new ArrayList<Map<String, Object>>());
                return novo;
            });
            itensDo(grupo).add(item);
        }

        List<Map<String, Object>> lista = new ArrayList<>(grupos.values());
        for (Map<String, Object> grupo : lista) {
            BigDecimal total = itensDo(grupo).stream()
                    .map(i -> BigDecimal.valueOf(numero(i.get("custo_sugerido_brl")).doubleValue()))
                    .reduce(BigDecimal.ZERO, BigDecimal::add)
                    .setScale(2, RoundingMode.HALF_UP);
            String comprarAte = itensDo(grupo).stream()
                    .map(i -> (String) i.get("comprar_ate"))
                    .filter(Objects::nonNull)
                    .min(Comparator.naturalOrder())
                    .orElse(null);
            grupo.put("total_brl", total);
            grupo.put("comprar_ate", comprarAte);
        }
        lista.sort(Comparator.comparing(g -> g.get("comprar_ate") == null ? "9999" : (String) g.get("comprar_ate")));
        return lista;
    }

    @Transactional
    public Pedido criar(String idFornecedor, List<NovoItem> itens, Usuario usuario, String observacao) {
        if (idFornecedor == null || !pedidos.fornecedorExiste(idFornecedor)) {
            throw new ErroDeNegocio("Fornecedor não encontrado.");
        }

        Map<String, Integer> limpos = new LinkedHashMap<>();
        Map<String, BigDecimal> custos = new LinkedHashMap<>();
        for (NovoItem item : itens == null ? List.<NovoItem>of() : itens) {
            String sku = item.sku() == null ? "" : item.sku().trim();
            if (item.quantidade() == null) {
                throw new ErroDeNegocio("Quantidade inválida para " + sku + ".");
            }
            if (item.quantidade() <= 0) {
                continue;
            }
            BigDecimal custo = pedidos.custoDoProduto(sku)
                    .orElseThrow(() -> new ErroDeNegocio("Produto não encontrado.", HttpStatus.NOT_FOUND));
            limpos.merge(sku, item.quantidade(), Integer::sum);
            custos.put(sku, custo);
        }
        if (limpos.isEmpty()) {
            throw new ErroDeNegocio("O pedido precisa ter pelo menos um item com quantidade.");
        }

        String id = pedidos.proximoId();
        String obs = observacao == null || observacao.isBlank() ? null : observacao.substring(0, Math.min(observacao.length(), 300));
        pedidos.inserir(id, idFornecedor, usuario.nome(), obs);
        limpos.forEach((sku, quantidade) -> pedidos.inserirItem(id, sku, quantidade, custos.get(sku)));
        Pedido criado = buscar(id);
        auditoria.registrar(usuario, "criar", "pedido", id, null,
                Map.of("id_fornecedor", idFornecedor, "itens", limpos, "total_brl", criado.totalBrl()));
        return criado;
    }

    /** Um pedido por fornecedor com as sugestões (ou só dos fornecedores informados). */
    @Transactional
    public List<Pedido> gerar(List<String> fornecedores, Usuario usuario, String autorizacao) {
        List<Pedido> criados = new ArrayList<>();
        for (Map<String, Object> grupo : sugestoes(autorizacao)) {
            String idFornecedor = String.valueOf(grupo.get("id_fornecedor"));
            if (fornecedores != null && !fornecedores.isEmpty() && !fornecedores.contains(idFornecedor)) {
                continue;
            }
            List<NovoItem> itens = itensDo(grupo).stream()
                    .map(i -> new NovoItem(String.valueOf(i.get("sku")), numero(i.get("quantidade_sugerida")).intValue()))
                    .toList();
            criados.add(criar(idFornecedor, itens, usuario, OBSERVACAO_GERADO));
        }
        return criados;
    }

    @Transactional
    public Pedido mudarStatus(String idPedido, String acao, Usuario usuario) {
        Pedido pedido = buscar(idPedido);

        switch (acao) {
            case "enviar" -> {
                if (!"Aberto".equals(pedido.status())) {
                    throw new ErroDeNegocio("Só pedidos abertos podem ser enviados (este está "
                            + pedido.status().toLowerCase() + ").", HttpStatus.CONFLICT);
                }
                pedidos.marcarEnviado(idPedido);
            }
            case "cancelar" -> {
                exigirEmAndamento(pedido);
                pedidos.marcarCancelado(idPedido);
            }
            case "receber" -> {
                exigirEmAndamento(pedido);
                for (ItemPedido item : pedido.itens()) {
                    estoque.registrarEntrada(item.sku(), item.quantidade(), idPedido, pedido.fornecedor(), usuario.nome());
                }
                pedidos.marcarRecebido(idPedido, usuario.nome());
            }
            default -> throw new ErroDeNegocio("Ação inválida. Use enviar, receber ou cancelar.");
        }
        Pedido atualizado = buscar(idPedido);
        auditoria.registrar(usuario, acao, "pedido", idPedido,
                Map.of("status", pedido.status()), Map.of("status", atualizado.status()));
        return atualizado;
    }

    private static void exigirEmAndamento(Pedido pedido) {
        if (!pedido.emAndamento()) {
            throw new ErroDeNegocio("Este pedido já está " + pedido.status().toLowerCase() + ".", HttpStatus.CONFLICT);
        }
    }

    @SuppressWarnings("unchecked")
    private static List<Map<String, Object>> itensDo(Map<String, Object> grupo) {
        return (List<Map<String, Object>>) grupo.get("itens");
    }

    private static Number numero(Object valor) {
        return valor instanceof Number n ? n : 0;
    }
}
