// =========================================
// SMART STOCK MANAGER
// COMPRAS.JS — previsão, sugestões e pedidos de compra
// =========================================

(async function () {

    const F = window.SmartFormat;
    const PAGE_SIZE = 25;

    const SITUATION = {
        sem_estoque: { label: "Sem estoque", badge: "status-low" },
        comprar_agora: { label: "Comprar agora", badge: "status-low" },
        comprar_em_breve: { label: "Comprar em breve", badge: "status-warning" },
        ok: { label: "OK", badge: "status-normal" },
        sem_giro: { label: "Sem giro", badge: "status-neutral" }
    };

    const ORDER_STATUS = {
        Aberto: "status-warning",
        Enviado: "status-info",
        Recebido: "status-normal",
        Cancelado: "status-neutral"
    };

    const isoToBr = iso => (iso ? iso.split("-").reverse().join("/") : "—");
    const el = id => document.getElementById(id);

    let forecast, orders, suggestions;
    let page = 1;


    // ---------- Carregamento ----------

    async function load() {
        [forecast, orders, suggestions] = await Promise.all([
            SmartAPI.forecast(),
            SmartAPI.orders(),
            SmartAPI.orderSuggestions()
        ]);
    }

    try {
        await load();
    } catch (error) {
        document.querySelector(".page-content").innerHTML += `
            <p class="offline-banner"><strong>Esta tela precisa do servidor.</strong> ${F.escapeHtml(error.message)}</p>`;
        document.querySelectorAll(".report-section, .kpi-row, #generate-all").forEach(node => node.hidden = true);
        return;
    }


    // ---------- KPIs ----------

    function renderKpis() {
        const summary = forecast.resumo;
        const open = orders.filter(o => o.status === "Aberto" || o.status === "Enviado");
        const today = forecast.data_referencia;

        el("forecast-subtitle").textContent =
            `Previsão com base nas saídas dos últimos ${forecast.janela_dias} dias · referência ${isoToBr(today)}.`;

        el("kpi-items").textContent = F.number(summary.itens_a_comprar);
        el("kpi-items-note").textContent = `de ${F.number(forecast.itens.length)} produtos`;
        const custo = summary.custo_total_brl;
        el("kpi-cost").textContent = custo >= 1e6
            ? `R$ ${(custo / 1e6).toLocaleString("pt-BR", { maximumFractionDigits: 2 })} mi`
            : custo >= 1e4 ? `R$ ${Math.round(custo / 1e3).toLocaleString("pt-BR")} mil` : F.money(custo);
        el("kpi-cost").title = F.money(custo);

        const deadline = summary.proxima_data_limite;
        el("kpi-deadline").textContent = deadline ? isoToBr(deadline).slice(0, 5) : "—";
        const late = deadline && deadline < today;
        el("kpi-deadline-note").textContent = deadline ? (late ? "prazo já passou" : "data limite de compra") : "nenhuma compra pendente";
        el("kpi-deadline-note").className = "kpi-delta " + (late ? "is-down" : "");

        el("kpi-empty").textContent = F.number(summary.por_situacao.sem_estoque || 0);

        el("kpi-orders").textContent = F.number(open.length);
        el("kpi-orders-note").textContent = open.length
            ? F.money(open.reduce((t, o) => t + o.total_brl, 0))
            : "nenhum em aberto";
    }


    // ---------- Sugestões por fornecedor ----------

    function renderSuggestions() {
        const container = el("suggestions");

        if (!suggestions.length) {
            container.innerHTML = '<p class="empty-note">Nenhuma sugestão pendente: os itens que precisam de compra já estão em pedidos abertos.</p>';
            el("generate-all").disabled = true;
            return;
        }

        el("generate-all").disabled = false;

        container.innerHTML = suggestions.map(group => {
            const late = group.comprar_ate && group.comprar_ate < forecast.data_referencia;
            return `
                <article class="suggestion">
                    <div class="suggestion-head">
                        <div>
                            <strong>${F.escapeHtml(group.fornecedor)}</strong>
                            <small>${group.itens.length} ${group.itens.length === 1 ? "item" : "itens"} · entrega em ${group.prazo_dias} dias</small>
                        </div>
                        <div class="suggestion-meta">
                            <span class="${late ? "text-danger" : ""}">Comprar até <strong>${isoToBr(group.comprar_ate)}</strong>${late ? " (atrasado)" : ""}</span>
                            <strong class="suggestion-total">${F.money(group.total_brl)}</strong>
                            <button type="button" class="btn-sm btn-secondary" data-generate="${group.id_fornecedor}" data-admin-action>Gerar pedido</button>
                        </div>
                    </div>
                    <ul class="suggestion-items">
                        ${group.itens.map(item => `
                            <li>
                                <a class="product-link" href="product.html?code=${encodeURIComponent(item.sku)}">${F.escapeHtml(item.produto)}</a>
                                <span class="muted">${item.estoque_atual} em estoque · ${item.demanda_diaria.toLocaleString("pt-BR")}/dia</span>
                                <strong>${F.number(item.quantidade_sugerida)} ${item.unidade}</strong>
                            </li>`).join("")}
                    </ul>
                </article>`;
        }).join("");

        if (!SmartSession.isAdmin) {
            container.querySelectorAll("[data-admin-action]").forEach(button => button.remove());
        }
    }


    // ---------- Pedidos ----------

    function renderOrders() {
        const body = el("orders");

        if (!orders.length) {
            body.innerHTML = F.emptyRow(7, "Nenhum pedido ainda", "Gere a partir das sugestões acima: um clique por fornecedor.");
            return;
        }

        const admin = SmartSession.isAdmin;

        body.innerHTML = orders.map(order => {
            const active = order.status === "Aberto" || order.status === "Enviado";
            const actions = [
                `<button type="button" class="btn-sm btn-secondary" data-download="pdf" data-id="${order.id_pedido}">PDF</button>`,
                `<button type="button" class="btn-sm btn-secondary" data-download="xlsx" data-id="${order.id_pedido}">Excel</button>`,
                admin && order.status === "Aberto" ? `<button type="button" class="btn-sm" data-action="enviar" data-id="${order.id_pedido}">Enviar</button>` : "",
                active ? `<button type="button" class="btn-sm" data-action="receber" data-id="${order.id_pedido}">Receber</button>` : "",
                admin && active ? `<button type="button" class="btn-sm delete-button" data-action="cancelar" data-id="${order.id_pedido}">Cancelar</button>` : ""
            ].join("");

            const when = order.status === "Recebido"
                ? `Recebido ${F.dateTime(order.recebido_em)} · ${F.escapeHtml(order.recebido_por || "")}`
                : `${F.dateTime(order.criado_em)} · ${F.escapeHtml(order.criado_por || "")}`;

            return `
                <tr class="order-row" data-toggle="${order.id_pedido}">
                    <td><button type="button" class="link-button" aria-expanded="false" data-toggle="${order.id_pedido}">${order.id_pedido}</button></td>
                    <td>${F.escapeHtml(order.fornecedor)}</td>
                    <td class="num">${order.total_itens}</td>
                    <td class="num">${F.money(order.total_brl)}</td>
                    <td><span class="status ${ORDER_STATUS[order.status]}">${order.status}</span></td>
                    <td class="muted nowrap">${when}</td>
                    <td><div class="table-actions">${actions}</div></td>
                </tr>
                <tr class="order-items" id="items-${order.id_pedido}" hidden>
                    <td colspan="7">
                        <table class="mini-table">
                            <thead><tr><th>SKU</th><th>Produto</th><th class="num">Qtd.</th><th class="num">Custo unit.</th><th class="num">Total</th></tr></thead>
                            <tbody>${order.itens.map(item => `
                                <tr>
                                    <td class="muted">${item.sku}</td>
                                    <td>${F.escapeHtml(item.produto)}</td>
                                    <td class="num">${F.number(item.quantidade)} ${item.unidade}</td>
                                    <td class="num">${F.money(item.custo_unitario_brl)}</td>
                                    <td class="num">${F.money(item.total_brl)}</td>
                                </tr>`).join("")}
                            </tbody>
                        </table>
                    </td>
                </tr>`;
        }).join("");
    }


    // ---------- Previsão ----------

    function renderForecast() {
        const term = CrudUI.normalize(el("forecast-search").value);
        const filter = el("forecast-filter").value;

        const rows = forecast.itens.filter(item =>
            (!term || CrudUI.normalize(`${item.produto} ${item.sku} ${item.fornecedor}`).includes(term)) &&
            (!filter || (filter === "buy" ? item.quantidade_sugerida > 0 : item.situacao === filter))
        );

        const view = CrudUI.paginate(rows, page, PAGE_SIZE);
        page = view.page;
        el("forecast-count").textContent = `${F.number(rows.length)} produtos`;

        el("forecast").innerHTML = view.items.length ? view.items.map(item => {
            const info = SITUATION[item.situacao];
            const late = item.comprar_ate && item.comprar_ate < forecast.data_referencia;
            return `
                <tr>
                    <td><a class="product-link" href="product.html?code=${encodeURIComponent(item.sku)}">${F.escapeHtml(item.produto)}</a><small class="muted block">${item.sku}</small></td>
                    <td class="muted">${F.escapeHtml(item.fornecedor)}<small class="block">${item.prazo_dias} dias de entrega</small></td>
                    <td class="num"><strong>${F.number(item.estoque_atual)}</strong> <small class="muted">${item.unidade}</small></td>
                    <td class="num">${item.demanda_diaria.toLocaleString("pt-BR", { minimumFractionDigits: 2 })}</td>
                    <td class="num">${F.number(item.ponto_pedido)}</td>
                    <td class="num">${item.cobertura_dias === null ? "—" : `${Math.round(item.cobertura_dias)} dias`}</td>
                    <td class="nowrap">${isoToBr(item.ruptura_prevista)}</td>
                    <td class="nowrap ${late ? "text-danger" : ""}">${isoToBr(item.comprar_ate)}</td>
                    <td><span class="status ${info.badge}">${info.label}</span></td>
                    <td class="num">${item.quantidade_sugerida ? `<strong>${F.number(item.quantidade_sugerida)}</strong>` : "—"}</td>
                </tr>`;
        }).join("") : F.emptyRow(10, "Nenhum produto nessa situação", "Bom sinal: nada para comprar com esse filtro.", F.LIMPAR);

        CrudUI.renderPager(el("forecast-pager"), page, view.pages, next => {
            page = next;
            renderForecast();
        });
    }

    ["forecast-search", "forecast-filter"].forEach(id => el(id).addEventListener("input", () => {
        page = 1;
        renderForecast();
    }));


    // ---------- Anomalias ----------

    function renderAnomalies() {
        const list = forecast.anomalias || [];
        el("anomalies").innerHTML = list.length
            ? `<ul class="anomaly-list">${list.map(a => `
                <li>
                    <strong>${F.escapeHtml(a.produto)}</strong>
                    <span>${F.escapeHtml(a.tipo_movimentacao)} de <strong>${a.quantidade}</strong> em ${F.dateTime(a.data_hora)}</span>
                    <span class="muted">${a.vezes_acima}× a saída típica (${a.mediana_produto})</span>
                </li>`).join("")}</ul>`
            : '<p class="empty-note">Nenhuma saída fora do padrão nos últimos 30 dias.</p>';
    }


    // ---------- Ações ----------

    async function refresh(message) {
        await load();
        renderAll();
        if (message) {
            CrudUI.toast(message);
        }
    }

    el("generate-all").addEventListener("click", async () => {
        if (!confirm(`Gerar ${suggestions.length} pedidos (um por fornecedor) com todas as sugestões?`)) {
            return;
        }
        try {
            const created = await SmartAPI.generateOrders();
            await refresh(`${created.length} pedidos criados.`);
        } catch (error) {
            CrudUI.toast(error.message, "error");
        }
    });

    document.querySelector(".page-content").addEventListener("click", async event => {
        const button = event.target.closest("button");
        if (!button) {
            return;
        }

        try {
            if (button.dataset.generate) {
                const [created] = await SmartAPI.generateOrders([button.dataset.generate]);
                await refresh(`Pedido ${created.id_pedido} criado para ${created.fornecedor}.`);
            }

            if (button.dataset.action) {
                const verbs = { enviar: "Marcar como enviado", receber: "Receber (lança as entradas no estoque)", cancelar: "Cancelar" };
                if (!confirm(`${verbs[button.dataset.action]} o pedido ${button.dataset.id}?`)) {
                    return;
                }
                const order = await SmartAPI.orderAction(button.dataset.id, button.dataset.action);
                await refresh(`Pedido ${order.id_pedido}: ${order.status.toLowerCase()}.`);
            }

            if (button.dataset.download) {
                await SmartAPI.download(`/api/pedidos/${button.dataset.id}/${button.dataset.download}`, `${button.dataset.id}.${button.dataset.download}`);
            }

            if (button.dataset.toggle) {
                const row = el(`items-${button.dataset.toggle}`);
                row.hidden = !row.hidden;
                button.setAttribute("aria-expanded", String(!row.hidden));
            }
        } catch (error) {
            CrudUI.toast(error.message, "error");
        }
    });

    function renderAll() {
        renderKpis();
        renderSuggestions();
        renderOrders();
        renderForecast();
        renderAnomalies();
    }

    renderAll();

    // Link vindo da busca, das notificações ou do painel do fornecedor: compras.html?pedido=PC-...
    const pedidoLink = new URLSearchParams(location.search).get("pedido");
    const linha = pedidoLink && document.querySelector(`button[data-toggle="${CSS.escape(pedidoLink)}"]`);
    if (linha) {
        linha.click();
        linha.closest("tr").scrollIntoView({ block: "center" });
        linha.closest("tr").classList.add("is-highlight");
    }

    // Pedido gerado pelo Smart AI: atualiza a tela
    document.addEventListener("smart:dados-alterados", () => refresh());

})();
