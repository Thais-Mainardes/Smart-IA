// =========================================
// SMART STOCK MANAGER
// PRODUCTS.JS — catálogo de produtos
// =========================================

(async function () {

    const F = window.SmartFormat;
    const PAGE_SIZE = 25;

    let data = await SmartAPI.load();
    let page = 1;
    let editing = null;

    if (!data.online) {
        SmartAPI.showOfflineBanner(data.copyDate);
    }

    const list = document.getElementById("product-list");
    const pager = document.getElementById("product-pager");
    const search = document.getElementById("product-search");
    const categoryFilter = document.getElementById("filter-category");
    const statusFilter = document.getElementById("filter-status");
    const count = document.getElementById("product-count");

    const ui = CrudUI.setupModal("product-modal");
    const field = id => document.getElementById(id);


    // ---------- Filtros ----------

    function fillOptions() {
        const categories = [...new Set(data.products.map(p => p.category))].sort();
        const selected = categoryFilter.value;

        categoryFilter.innerHTML = '<option value="">Todas</option>' +
            categories.map(c => `<option>${F.escapeHtml(c)}</option>`).join("");
        categoryFilter.value = selected;

        field("category-options").innerHTML =
            categories.map(c => `<option value="${F.escapeHtml(c)}"></option>`).join("");

        field("product-supplier").innerHTML = data.suppliers
            .map(s => `<option value="${s.id}">${F.escapeHtml(s.name)}</option>`).join("");

        field("product-unit").innerHTML = F.UNITS
            .map(u => `<option>${u}</option>`).join("");
    }

    // Abre já filtrado quando vem de um link (?status=low).
    const params = new URLSearchParams(location.search);
    if (params.get("status")) {
        statusFilter.value = params.get("status");
    }

    function filtered() {
        const term = CrudUI.normalize(search.value);
        const category = categoryFilter.value;
        const status = statusFilter.value;

        return data.products.filter(p =>
            (!term || CrudUI.normalize(`${p.name} ${p.code}`).includes(term)) &&
            (!category || p.category === category) &&
            (!status || p.status === status)
        );
    }


    // ---------- Tabela ----------

    const STATUS_ORDEM = { low: 0, warning: 1, normal: 2 };
    const ordem = CrudUI.sortable(list.closest("table"), {
        0: p => p.name,
        1: p => p.supplier,
        2: p => p.stock,
        3: p => p.minimumStock,
        4: p => p.maximumStock,
        5: p => STATUS_ORDEM[p.status] ?? 3
    }, () => { page = 1; render(); }, "produtos");

    function render() {
        const rows = ordem.apply(filtered());
        const view = CrudUI.paginate(rows, page, PAGE_SIZE);
        page = view.page;

        count.textContent = `${F.number(rows.length)} de ${F.number(data.products.length)} produtos`;

        list.innerHTML = view.items.length
            ? view.items.map(p => `
                <tr>
                    <td class="cell-main">
                        <div class="cell-thumb">
                            <a href="product.html?code=${encodeURIComponent(p.code)}" tabindex="-1" aria-hidden="true">${F.thumb(p)}</a>
                            <div>
                                <a class="product-link" href="product.html?code=${encodeURIComponent(p.code)}">${F.escapeHtml(p.name)}</a>
                                <small class="block muted">${p.code} · ${F.escapeHtml(p.category)}</small>
                            </div>
                        </div>
                    </td>
                    <td><a class="muted-link" href="fornecedor.html?id=${encodeURIComponent(p.supplierId)}">${F.escapeHtml(p.supplier)}</a></td>
                    <td class="num"><strong>${F.number(p.stock)}</strong> <small class="muted">${p.unit}</small></td>
                    <td class="num muted">${F.number(p.minimumStock)}</td>
                    <td class="num muted">${F.number(p.maximumStock)}</td>
                    <td>${F.statusBadge(p.status)}</td>
                    <td class="cell-actions">${SmartSession.isAdmin ? `
                        <div class="table-actions">
                            <button type="button" class="edit-button" data-edit="${p.code}">Editar</button>
                            <button type="button" class="delete-button" data-delete="${p.code}">Excluir</button>
                        </div>` : ""}
                    </td>
                </tr>
            `).join("")
            : F.emptyRow(7, "Nenhum produto encontrado", "Busque pelo nome, SKU ou categoria.", F.LIMPAR);

        CrudUI.renderPager(pager, page, view.pages, next => {
            page = next;
            render();
        });
    }

    [search, categoryFilter, statusFilter].forEach(control => {
        control.addEventListener("input", () => {
            page = 1;
            render();
        });
    });


    // ---------- Cadastro e edição ----------

    function requireOnline() {
        if (!data.online) {
            CrudUI.toast("Ligue o servidor (python server.py) para cadastrar e editar.", "error");
            return false;
        }
        return true;
    }

    // ---------- Planilhas: exportar e importar ----------

    document.getElementById("export-products").addEventListener("click", () => {
        if (!requireOnline()) return;
        SmartAPI.download("/api/planilhas/produtos.xlsx", "produtos.xlsx")
            .catch(error => CrudUI.toast(error.message, "error"));
    });

    const importUI = CrudUI.setupModal("import-modal");
    const importFile = document.getElementById("import-file");
    const importReport = document.getElementById("import-report");
    const importSubmit = document.getElementById("import-submit");
    let checked = null;   // arquivo já verificado sem erros

    function resetImport() {
        checked = null;
        importReport.hidden = true;
        importSubmit.textContent = "Verificar planilha";
        importSubmit.disabled = false;
    }

    document.getElementById("import-products").addEventListener("click", event => {
        if (!requireOnline()) return;
        resetImport();
        importUI.open(event.currentTarget);
    });

    document.getElementById("import-template").addEventListener("click", event => {
        event.preventDefault();
        SmartAPI.download("/api/planilhas/produtos/modelo.xlsx", "modelo-produtos.xlsx")
            .catch(error => CrudUI.toast(error.message, "error"));
    });

    importFile.addEventListener("change", resetImport);

    importUI.form.addEventListener("submit", async event => {
        event.preventDefault();
        const file = importFile.files[0];
        if (!file) {
            importUI.showError("Escolha um arquivo .xlsx ou .csv.", "import-file");
            return;
        }
        importSubmit.disabled = true;
        try {
            const result = await SmartAPI.importProducts(file, checked === file);
            if (result.gravado) {
                importUI.close();
                CrudUI.toast(`Planilha importada: ${result.criar} criado(s), ${result.atualizar} atualizado(s).`);
                setTimeout(() => location.reload(), 900);
                return;
            }
            const ok = !result.erros.length;
            importReport.hidden = false;
            importReport.innerHTML = `
                <p class="import-summary ${ok ? "is-ok" : "is-error"}">
                    ${ok ? "Tudo certo." : `${result.erros.length} linha(s) com problema. Corrija na planilha e envie de novo; nada foi gravado.`}
                    <span>${result.criar} produto(s) novo(s) · ${result.atualizar} atualização(ões)</span>
                </p>
                ${ok ? "" : `<div class="import-errors"><table class="data-table">
                    <thead><tr><th class="num">Linha</th><th>Produto</th><th>Problema</th></tr></thead>
                    <tbody>${result.erros.slice(0, 50).map(e => `<tr>
                        <td class="num">${e.linha}</td>
                        <td>${F.escapeHtml(e.produto || e.sku || "—")}</td>
                        <td>${F.escapeHtml(e.erro)}</td></tr>`).join("")}</tbody>
                </table>${result.erros.length > 50 ? `<p class="muted">… e mais ${result.erros.length - 50}.</p>` : ""}</div>`}`;
            checked = ok ? file : null;
            importSubmit.textContent = ok ? "Importar agora" : "Verificar de novo";
        } catch (error) {
            importUI.showError(error.message);
        } finally {
            importSubmit.disabled = false;
        }
    });

    // Atalhos vindos da busca global: products.html?novo=1 e ?importar=1
    const atalho = new URLSearchParams(location.search);
    if (SmartSession.isAdmin && data.online) {
        if (atalho.has("novo")) setTimeout(() => document.getElementById("add-product").click(), 0);
        if (atalho.has("importar")) setTimeout(() => document.getElementById("import-products").click(), 0);
    }

    // ---------- Foto no formulário ----------

    const photo = { file: null, remove: false };
    const photoInput = field("product-photo-input");
    const photoPreview = field("product-photo-preview");
    const photoClear = field("product-photo-clear");
    let previewUrl = null;

    function showPhoto(product) {
        if (previewUrl) URL.revokeObjectURL(previewUrl);
        previewUrl = null;
        if (photo.file) {
            previewUrl = URL.createObjectURL(photo.file);
            photoPreview.innerHTML = `<span class="thumb thumb-lg"><img src="${previewUrl}" alt="Prévia da foto"></span>`;
        } else {
            const base = product && !photo.remove ? product : { category: field("product-category").value, image: 0 };
            photoPreview.innerHTML = F.thumb(base, "lg");
        }
        const temFoto = !!photo.file || (product && product.image && !photo.remove);
        photoClear.hidden = !temFoto;
        photoInput.closest("label").firstChild.textContent = temFoto ? "Trocar foto" : "Escolher foto";
    }

    function resetPhoto(product) {
        photo.file = null;
        photo.remove = false;
        photoInput.value = "";
        showPhoto(product);
    }

    photoInput.addEventListener("change", () => {
        const file = photoInput.files[0];
        if (!file) return;
        if (file.size > 8 * 1024 * 1024) {
            ui.showError("A foto passa de 8 MB. Use uma imagem menor.");
            photoInput.value = "";
            return;
        }
        photo.file = file;
        photo.remove = false;
        showPhoto(editing);
    });

    photoClear.addEventListener("click", () => {
        photo.file = null;
        photo.remove = !!(editing && editing.image);
        photoInput.value = "";
        showPhoto(editing);
    });

    field("product-category").addEventListener("input", () => { if (!photo.file && !(editing && editing.image)) showPhoto(editing); });

    document.getElementById("add-product").addEventListener("click", event => {
        if (!requireOnline()) {
            return;
        }
        editing = null;
        ui.setTitle("Novo produto");
        ui.open(event.currentTarget);
        field("product-stock").value = 0;
        resetPhoto(null);
    });

    list.addEventListener("click", async event => {
        const editCode = event.target.dataset.edit;
        const deleteCode = event.target.dataset.delete;

        if (editCode && requireOnline()) {
            const p = data.products.find(item => item.code === editCode);
            editing = p;
            ui.setTitle(`Editar ${p.code}`);
            ui.open(event.target);
            field("product-name").value = p.name;
            field("product-category").value = p.category;
            field("product-supplier").value = p.supplierId;
            field("product-unit").value = p.unit;
            field("product-location").value = p.location;
            field("product-stock").value = p.stock;
            field("product-minimum").value = p.minimumStock;
            field("product-maximum").value = p.maximumStock;
            field("product-cost").value = p.cost;
            field("product-price").value = p.price;
            resetPhoto(p);
        }

        if (deleteCode && requireOnline()) {
            const p = data.products.find(item => item.code === deleteCode);

            if (!confirm(`Excluir ${p.name} (${p.code})?`)) {
                return;
            }

            try {
                await SmartAPI.deleteProduct(p.code);
                data.products = data.products.filter(item => item.code !== p.code);
                render();
                CrudUI.toast(`${p.name} excluído.`);
            } catch (error) {
                CrudUI.toast(error.message, "error");
            }
        }
    });

    ui.form.addEventListener("submit", async event => {
        event.preventDefault();

        const payload = {
            produto: field("product-name").value,
            categoria: field("product-category").value,
            id_fornecedor_padrao: field("product-supplier").value,
            unidade: field("product-unit").value,
            localizacao: field("product-location").value,
            estoque_atual: field("product-stock").value,
            estoque_minimo: field("product-minimum").value,
            estoque_maximo: field("product-maximum").value,
            custo_unitario_brl: field("product-cost").value,
            preco_venda_brl: field("product-price").value
        };

        try {
            const saved = editing
                ? await SmartAPI.updateProduct(editing.code, payload)
                : await SmartAPI.createProduct(payload);

            // Foto: enviada depois do produto salvo (o SKU novo só existe agora)
            saved.image = editing ? editing.image : 0;
            let photoError = null;
            try {
                if (photo.file) {
                    saved.image = (await SmartAPI.uploadImage(saved.code, photo.file)).versao;
                } else if (photo.remove) {
                    await SmartAPI.removeImage(saved.code);
                    saved.image = 0;
                }
            } catch (error) {
                photoError = error.message;
            }

            data.products = editing
                ? data.products.map(p => (p.code === saved.code ? saved : p))
                : [...data.products, saved];

            ui.close();
            fillOptions();
            render();
            if (photoError) {
                CrudUI.toast(`${saved.name} salvo, mas a foto não: ${photoError}`, "error");
            } else {
                CrudUI.toast(editing ? `${saved.name} atualizado.` : `${saved.name} cadastrado como ${saved.code}.`);
            }
        } catch (error) {
            ui.showError(error.message);
        }
    });

    fillOptions();
    render();

})();
