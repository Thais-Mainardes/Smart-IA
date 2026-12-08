// =========================================
// SMART STOCK MANAGER
// FORNECEDOR.JS — painel de um fornecedor
// =========================================

(async function () {

    const F = window.SmartFormat;
    const id = new URLSearchParams(location.search).get("id");
    const el = key => document.getElementById(key);

    const STATUS = { "Crítico": "low", "Estoque baixo": "warning", "Normal": "normal" };
    const ORDER_STATUS = {
        Aberto: "status-warning",
        Enviado: "status-info",
        Recebido: "status-normal",
        Cancelado: "status-neutral"
    };
    const curto = valor => (valor >= 1e6 ? `R$ ${F.number(valor / 1e6)} mi` : valor >= 1e4 ? `R$ ${F.number(Math.round(valor / 1e3))} mil` : F.money(valor));

    function naoEncontrado(texto) {
        el("sup-name").textContent = "Fornecedor não encontrado";
        el("sup-code").textContent = texto;
        document.querySelectorAll(".kpi-row, .product-overview, .table-card").forEach(s => { s.hidden = true; });
    }

    let painel;
    try {
        painel = await SmartAPI.supplierPanel(id || "");
    } catch (erro) {
        // Sem servidor: monta o básico com a cópia do banco
        const data = await SmartAPI.load();
        if (!data.online) SmartAPI.showOfflineBanner(data.copyDate);
        const s = data.suppliers.find(x => x.id === id);
        if (!s) {
            naoEncontrado(id ? `Nenhum fornecedor com o código ${id}.` : "Nenhum código informado.");
            return;
        }
        const produtos = data.products.filter(p => p.supplierId === id);
        painel = {
            id_fornecedor: s.id, razao_social: s.name, cnpj: s.cnpj, contato_principal: s.contact,
            telefone: s.phone, email: s.email, cidade_uf: s.city, lead_time_dias: s.leadTime,
            valor_estoque_brl: produtos.reduce((t, p) => t + p.stock * p.cost, 0),
            itens_a_comprar: null, custo_compra_brl: null, pedidos: [],
            lista_produtos: produtos.map(p => ({
                sku: p.code, produto: p.name, categoria: p.category, estoque_atual: p.stock, unidade: p.unit,
                estoque_minimo: p.minimumStock, estoque_maximo: p.maximumStock,
                status: F.STATUS[p.status]?.label || "Normal", valor_estoque_brl: p.stock * p.cost
            })),
            indicadores: { prazo_cadastrado_dias: s.leadTime, pedidos_recebidos: 0, compras_historico_brl: null }
        };
    }

    if (!painel) {
        naoEncontrado(`Nenhum fornecedor com o código ${id}.`);
        return;
    }

    const ind = painel.indicadores;
    document.title = `${painel.razao_social} - Smart Stock Manager`;
    el("sup-name").textContent = painel.razao_social;
    el("sup-code").textContent = `${painel.id_fornecedor} · ${painel.cidade_uf || ""}`;


    // ---------- Indicadores ----------

    el("k-otif").textContent = ind.entregas_no_prazo_pct == null ? "—" : `${F.number(ind.entregas_no_prazo_pct)}%`;
    el("k-otif-sub").textContent = ind.pedidos_recebidos
        ? `${ind.pedidos_recebidos} pedido(s) recebido(s)`
        : "Sem pedidos recebidos ainda";

    el("k-prazo").textContent = ind.prazo_real_medio_dias == null ? "—" : `${F.number(ind.prazo_real_medio_dias)} dias`;
    el("k-prazo-sub").textContent = `Prazo cadastrado: ${ind.prazo_cadastrado_dias} dia(s)`;

    el("k-valor").textContent = curto(painel.valor_estoque_brl || 0);
    el("k-valor-sub").textContent = `${painel.lista_produtos.length} produto(s)` +
        (painel.itens_a_comprar ? ` · ${painel.itens_a_comprar} a comprar` : "");

    el("k-compras").textContent = ind.compras_historico_brl == null ? "—" : curto(ind.compras_historico_brl);
    el("k-compras-sub").textContent = ind.ultima_entrada ? `Última entrada em ${F.date(ind.ultima_entrada)}` : "Entradas de compra registradas";


    // ---------- Cadastro ----------

    const info = [
        ["CNPJ", painel.cnpj],
        ["Contato", painel.contato_principal],
        ["Telefone", painel.telefone],
        ["E-mail", painel.email ? `<a class="muted-link" href="mailto:${F.escapeHtml(painel.email)}">${F.escapeHtml(painel.email)}</a>` : "—", true],
        ["Cidade", painel.cidade_uf],
        ["Prazo de entrega", `${painel.lead_time_dias} dia(s)`]
    ];
    el("sup-info").innerHTML = info.map(([rotulo, valor, html]) => `
        <div><span>${rotulo}</span><strong>${html ? valor : F.escapeHtml(valor || "—")}</strong></div>`).join("");


    // ---------- Produtos ----------

    el("sup-products").innerHTML = painel.lista_produtos.length ? painel.lista_produtos.map(p => `
        <tr>
            <td class="cell-main"><a class="product-link" href="product.html?code=${encodeURIComponent(p.sku)}">${F.escapeHtml(p.produto)}</a><small class="block muted">${F.escapeHtml(p.sku)} · ${F.escapeHtml(p.categoria)}</small></td>
            <td class="num">${F.number(p.estoque_atual)} ${F.escapeHtml(p.unidade)}</td>
            <td class="num">${F.number(p.estoque_minimo)} / ${F.number(p.estoque_maximo)}</td>
            <td class="num">${F.money(p.valor_estoque_brl)}</td>
            <td>${F.statusBadge(STATUS[p.status] || "normal")}</td>
        </tr>`).join("")
        : F.emptyRow(5, "Nenhum produto ligado a este fornecedor", "Defina o fornecedor padrão no cadastro do produto.");


    // ---------- Pedidos ----------

    el("sup-orders").innerHTML = painel.pedidos.length ? painel.pedidos.map(o => `
        <tr>
            <td><a class="product-link" href="compras.html?pedido=${encodeURIComponent(o.id_pedido)}">${F.escapeHtml(o.id_pedido)}</a></td>
            <td>${F.dateTime(o.criado_em)}</td>
            <td><span class="status ${ORDER_STATUS[o.status] || "status-neutral"}">${F.escapeHtml(o.status)}</span></td>
            <td class="num">${o.total_itens}</td>
            <td class="num">${F.money(o.total_brl)}</td>
            <td>${o.recebido_em ? F.dateTime(o.recebido_em) : "—"}</td>
        </tr>`).join("")
        : F.emptyRow(6, "Nenhum pedido de compra ainda", "Os pedidos aparecem aqui quando forem gerados em Compras.");

})();
