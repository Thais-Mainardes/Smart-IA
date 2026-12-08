// =========================================
// SMART STOCK MANAGER
// MOVEMENTS.JS — histórico e registro de movimentações
// =========================================

(async function () {

    const F = window.SmartFormat;
    const PAGE_SIZE = 50;

    const MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

    let data = await SmartAPI.load();
    let page = 1;

    if (!data.online) {
        SmartAPI.showOfflineBanner(data.copyDate);
    }

    const list = document.getElementById("movement-list");
    const pager = document.getElementById("movement-pager");
    const search = document.getElementById("movement-search");
    const kindFilter = document.getElementById("filter-kind");
    const monthFilter = document.getElementById("filter-month");
    const count = document.getElementById("movement-count");

    const ui = CrudUI.setupModal("movement-modal");
    const field = id => document.getElementById(id);


    // ---------- Filtros ----------

    kindFilter.innerHTML = '<option value="">Todos</option>' +
        F.MOVEMENT_TYPES.map(t => `<option>${t}</option>`).join("");

    function fillMonths() {
        const keys = [...new Set(data.movements.map(m => `${m.when.year}-${String(m.when.month + 1).padStart(2, "0")}`))]
            .sort()
            .reverse();

        monthFilter.innerHTML = '<option value="">Todos</option>' + keys.map(key => {
            const [year, month] = key.split("-");
            return `<option value="${key}">${MONTHS[Number(month) - 1]}/${year}</option>`;
        }).join("");
    }

    function filtered() {
        const term = CrudUI.normalize(search.value);
        const kind = kindFilter.value;
        const month = monthFilter.value;

        return data.movements.filter(m =>
            (!term || CrudUI.normalize(`${m.product} ${m.productCode} ${m.document} ${m.partner} ${m.responsible}`).includes(term)) &&
            (!kind || m.kind === kind) &&
            (!month || m.dateTime.startsWith(month))
        );
    }


    // ---------- Tabela ----------

    const ordem = CrudUI.sortable(list.closest("table"), {
        0: m => m.dateTime,
        1: m => m.product,
        2: m => m.kind,
        3: m => m.signedQuantity,
        4: m => m.total,
        5: m => m.partner,
        6: m => m.responsible
    }, () => { page = 1; render(); }, "movimentacoes");

    function render() {
        const rows = ordem.apply(filtered());
        const view = CrudUI.paginate(rows, page, PAGE_SIZE);
        page = view.page;

        const entries = rows.filter(m => m.signedQuantity > 0).length;
        count.textContent = `${F.number(rows.length)} movimentações · ${F.number(entries)} entradas · ${F.number(rows.length - entries)} saídas`;

        list.innerHTML = view.items.length
            ? view.items.map(m => `
                <tr>
                    <td class="muted nowrap">${F.dateTime(m.dateTime)}</td>
                    <td>
                        <a class="product-link" href="product.html?code=${encodeURIComponent(m.productCode)}">${F.escapeHtml(m.product)}</a>
                        <small class="muted block">${m.productCode}</small>
                    </td>
                    <td class="nowrap"><span class="${m.signedQuantity >= 0 ? "movement-entry" : "movement-exit"}">${F.escapeHtml(m.kind)}</span></td>
                    <td class="num"><strong>${m.signedQuantity > 0 ? "+" : "−"}${F.number(m.quantity)}</strong> <small class="muted">${m.unit}</small></td>
                    <td class="num">${F.money(m.total)}</td>
                    <td>
                        ${F.escapeHtml(m.partner) || "—"}
                        ${m.document ? `<small class="muted block">${F.escapeHtml(m.document)}</small>` : ""}
                    </td>
                    <td class="muted nowrap">${F.escapeHtml(m.responsible) || "—"}</td>
                </tr>
            `).join("")
            : F.emptyRow(7, "Nenhuma movimentação encontrada", "Mude a busca ou os filtros.", F.LIMPAR);

        CrudUI.renderPager(pager, page, view.pages, next => {
            page = next;
            render();
            list.closest(".table-card").scrollIntoView({ behavior: "smooth", block: "start" });
        });
    }

    [search, kindFilter, monthFilter].forEach(control => {
        control.addEventListener("input", () => {
            page = 1;
            render();
        });
    });


    // ---------- Formulário ----------

    field("movement-kind").innerHTML = F.MOVEMENT_TYPES.map(t => `<option>${t}</option>`).join("");

    function fillProducts() {
        field("movement-product-options").innerHTML = data.products
            .map(p => `<option value="${p.code} · ${F.escapeHtml(p.name)}"></option>`).join("");
    }

    function selectedProduct() {
        const code = field("movement-product").value.split("·")[0].trim().toUpperCase();
        return data.products.find(p => p.code === code);
    }

    function updateHints() {
        const product = selectedProduct();
        const kind = field("movement-kind").value;
        const info = field("movement-product-info");

        info.textContent = product
            ? `Estoque atual: ${F.number(product.stock)} ${product.unit} · mínimo ${F.number(product.minimumStock)} · máximo ${F.number(product.maximumStock)}`
            : "Escolha um produto da lista.";

        field("movement-quantity-hint").textContent = kind === "Ajuste (Inventário)"
            ? "Use número negativo para baixar e positivo para acrescentar."
            : "Informe a quantidade sem sinal.";

        if (product && kind === "Entrada (Compra)" && !field("movement-partner").value) {
            field("movement-partner").placeholder = product.supplier;
        }
    }

    ["movement-product", "movement-kind"].forEach(id => field(id).addEventListener("input", updateHints));

    document.getElementById("new-movement").addEventListener("click", event => {
        if (!data.online) {
            CrudUI.toast("Ligue o servidor (python server.py) para registrar movimentações.", "error");
            return;
        }
        ui.open(event.currentTarget);
        field("movement-responsible").value = SmartSession.user?.nome || "";
        updateHints();
    });

    // Atalho vindo da busca global: movements.html?nova=1
    if (new URLSearchParams(location.search).has("nova") && data.online) {
        setTimeout(() => document.getElementById("new-movement").click(), 0);
    }

    ui.form.addEventListener("submit", async event => {
        event.preventDefault();

        const product = selectedProduct();

        if (!product) {
            ui.showError("Escolha um produto da lista.", "movement-product");
            return;
        }

        const kind = field("movement-kind").value;

        try {
            const saved = await SmartAPI.createMovement({
                sku: product.code,
                tipo_movimentacao: kind,
                quantidade: field("movement-quantity").value,
                documento_ref: field("movement-document").value,
                parceiro_origem_destino: field("movement-partner").value ||
                    (kind === "Entrada (Compra)" ? product.supplier : ""),
                responsavel: SmartSession.user?.nome
            });

            data.movements.unshift(saved);
            product.stock += saved.signedQuantity;
            product.status = F.statusKey(product.stock, product.minimumStock);

            ui.close();
            fillMonths();
            render();
            CrudUI.toast(`${saved.kind}: ${saved.quantity} ${saved.unit} de ${product.name}. Estoque agora: ${product.stock}.`);
        } catch (error) {
            ui.showError(error.message, "movement-quantity");
        }
    });

    fillMonths();
    fillProducts();
    render();

})();
