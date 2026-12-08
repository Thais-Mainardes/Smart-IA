// =========================================
// SMART STOCK MANAGER
// PRODUCT.JS — detalhe de um produto
// =========================================

(async function () {

    const F = window.SmartFormat;
    const code = new URLSearchParams(location.search).get("code");

    const data = await SmartAPI.load();

    if (!data.online) {
        SmartAPI.showOfflineBanner(data.copyDate);
    }

    const product = data.products.find(p => p.code === code);
    const field = id => document.getElementById(id);

    if (!product) {
        field("product-name").textContent = "Produto não encontrado";
        field("product-code").textContent = code ? `Nenhum produto com o código ${code}.` : "Nenhum código informado.";
        document.querySelector(".product-overview").hidden = true;
        document.querySelector(".product-history").hidden = true;
        return;
    }

    document.title = `${product.name} - Smart Stock Manager`;

    field("product-name").textContent = product.name;
    field("product-code").textContent = `${product.code} · ${product.category}`;
    field("product-status").innerHTML = F.statusBadge(product.status);


    // ---------- Informações ----------

    const margin = product.price ? ((product.price - product.cost) / product.price) * 100 : 0;

    const info = [
        ["Fornecedor padrão", product.supplier],
        ["Prazo de entrega", `${product.leadTime} dias`],
        ["Localização", product.location || "—"],
        ["Unidade", product.unit],
        ["Custo unitário", F.money(product.cost)],
        ["Preço de venda", F.money(product.price)],
        ["Margem", `${margin.toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`],
        ["Valor em estoque (custo)", F.money(product.stock * product.cost)],
        ["Sugestão de compra", product.reorder ? `${F.number(product.reorder)} ${product.unit}` : "—"]
    ];

    field("product-info").innerHTML = info.map(([label, value]) => `
        <div><span>${label}</span><strong>${F.escapeHtml(value)}</strong></div>
    `).join("");


    // ---------- Estoque ----------

    field("stock-number").textContent = F.number(product.stock);

    const max = Math.max(product.maximumStock, product.stock, 1);
    const pct = value => `${Math.min((value / max) * 100, 100)}%`;

    field("stock-range").innerHTML = `
        <div class="stock-bar" role="img" aria-label="Estoque ${product.stock} de ${product.maximumStock}, mínimo ${product.minimumStock}">
            <i class="stock-fill is-${product.status}" style="width:${pct(product.stock)}"></i>
            <b class="stock-min" style="left:${pct(product.minimumStock)}"></b>
        </div>
        <div class="stock-scale">
            <span>0</span>
            <span>mín. ${F.number(product.minimumStock)}</span>
            <span>máx. ${F.number(product.maximumStock)}</span>
        </div>
    `;

    field("stock-note").textContent = `${product.unit} disponíveis`;


    // ---------- Histórico ----------

    const history = data.movements.filter(m => m.productCode === product.code);
    const entries = history.filter(m => m.signedQuantity > 0).reduce((t, m) => t + m.quantity, 0);
    const exits = history.filter(m => m.signedQuantity < 0).reduce((t, m) => t + m.quantity, 0);

    field("history-subtitle").textContent =
        `${history.length} movimentações · ${F.number(entries)} ${product.unit} entraram e ${F.number(exits)} saíram`;

    field("product-movements").innerHTML = history.length
        ? history.map(m => `
            <tr>
                <td class="muted nowrap">${F.dateTime(m.dateTime)}</td>
                <td><span class="${m.signedQuantity >= 0 ? "movement-entry" : "movement-exit"}">${F.escapeHtml(m.kind)}</span></td>
                <td class="num"><strong>${m.signedQuantity > 0 ? "+" : "−"}${F.number(m.quantity)}</strong></td>
                <td class="num">${F.money(m.total)}</td>
                <td class="muted">${F.escapeHtml(m.document) || "—"}</td>
                <td>${F.escapeHtml(m.partner) || "—"}</td>
                <td class="muted">${F.escapeHtml(m.responsible) || "—"}</td>
            </tr>
        `).join("")
        : F.emptyRow(7, "Nenhuma movimentação ainda", "Registre a primeira entrada deste produto.", '<a class="btn-secondary btn-sm" href="movements.html?nova=1">Nova movimentação</a>');

})();
