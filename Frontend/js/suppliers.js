// =========================================
// SMART STOCK MANAGER
// SUPPLIERS.JS — fornecedores
// =========================================

(async function () {

    const F = window.SmartFormat;

    let data = await SmartAPI.load();

    if (!data.online) {
        SmartAPI.showOfflineBanner(data.copyDate);
    }

    const list = document.getElementById("supplier-list");
    const search = document.getElementById("supplier-search");
    const count = document.getElementById("supplier-count");

    const ui = CrudUI.setupModal("supplier-modal");
    const field = id => document.getElementById(id);

    const ordem = CrudUI.sortable(list.closest("table"), {
        0: s => s.name,
        1: s => s.contact,
        3: s => s.city,
        4: s => s.leadTime,
        5: s => s.products
    }, () => render(), "fornecedores");

    function render() {
        const term = CrudUI.normalize(search.value);
        const rows = ordem.apply(data.suppliers.filter(s =>
            !term || CrudUI.normalize(`${s.name} ${s.cnpj} ${s.city} ${s.contact}`).includes(term)
        ));

        count.textContent = `${F.number(rows.length)} de ${F.number(data.suppliers.length)} fornecedores`;

        list.innerHTML = rows.length
            ? rows.map(s => `
                <tr>
                    <td class="cell-main">
                        <a class="product-link" href="fornecedor.html?id=${encodeURIComponent(s.id)}">${F.escapeHtml(s.name)}</a>
                        <small class="block muted">${s.id} · CNPJ ${F.escapeHtml(s.cnpj)}</small>
                    </td>
                    <td>
                        ${F.escapeHtml(s.contact) || "—"}
                        ${s.email ? `<small class="block"><a class="muted-link" href="mailto:${F.escapeHtml(s.email)}">${F.escapeHtml(s.email)}</a></small>` : ""}
                    </td>
                    <td class="nowrap">${F.escapeHtml(s.phone) || "—"}</td>
                    <td class="muted nowrap">${F.escapeHtml(s.city) || "—"}</td>
                    <td class="num">${s.leadTime} ${s.leadTime === 1 ? "dia" : "dias"}</td>
                    <td class="num">${F.number(s.products)}</td>
                </tr>
            `).join("")
            : F.emptyRow(6, "Nenhum fornecedor encontrado", "Confira a grafia ou busque pelo CNPJ.", F.LIMPAR);
    }

    search.addEventListener("input", render);

    // Máscara simples de CNPJ: 00.000.000/0000-00
    field("supplier-cnpj").addEventListener("input", event => {
        const digits = event.target.value.replace(/\D/g, "").slice(0, 14);
        event.target.value = digits
            .replace(/^(\d{2})(\d)/, "$1.$2")
            .replace(/^(\d{2})\.(\d{3})(\d)/, "$1.$2.$3")
            .replace(/\.(\d{3})(\d)/, ".$1/$2")
            .replace(/(\d{4})(\d)/, "$1-$2");
    });

    document.getElementById("new-supplier").addEventListener("click", event => {
        if (!data.online) {
            CrudUI.toast("Ligue o servidor (python server.py) para cadastrar fornecedores.", "error");
            return;
        }
        ui.open(event.currentTarget);
    });

    ui.form.addEventListener("submit", async event => {
        event.preventDefault();

        try {
            const saved = await SmartAPI.createSupplier({
                razao_social: field("supplier-name").value,
                cnpj: field("supplier-cnpj").value,
                contato_principal: field("supplier-contact").value,
                telefone: field("supplier-phone").value,
                email: field("supplier-email").value,
                cidade_uf: field("supplier-city").value,
                lead_time_dias: field("supplier-lead").value
            });

            data.suppliers.push(saved);
            ui.close();
            render();
            CrudUI.toast(`${saved.name} cadastrado como ${saved.id}.`);
        } catch (error) {
            ui.showError(error.message);
        }
    });

    render();

})();
