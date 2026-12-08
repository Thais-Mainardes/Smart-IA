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


    // ---------- Foto ----------

    const photoBox = field("product-photo");
    const podeEditar = data.online && window.SmartSession && SmartSession.isAdmin;

    function renderPhoto(mensagem = "") {
        const temFoto = !!product.image;
        photoBox.classList.toggle("is-empty", !temFoto);
        photoBox.innerHTML = `
            <div class="photo-frame" ${podeEditar ? 'tabindex="0" role="button" aria-label="Enviar foto do produto"' : ""}>
                ${temFoto
                    ? `<img src="${F.imageUrl(product.code, product.image)}" alt="Foto de ${F.escapeHtml(product.name)}">`
                    : F.thumb(product, "xl")}
                ${podeEditar && !temFoto ? '<span class="photo-hint">Arraste uma foto aqui<br>ou clique para escolher</span>' : ""}
            </div>
            ${podeEditar ? `
                <figcaption class="photo-actions">
                    <label class="btn-secondary btn-sm">${temFoto ? "Trocar foto" : "Enviar foto"}
                        <input type="file" accept="image/jpeg,image/png,image/webp,image/gif" class="file-oculto" data-photo-input>
                    </label>
                    ${temFoto ? '<button type="button" class="btn-secondary btn-sm" data-photo-remove>Remover</button>' : ""}
                </figcaption>` : ""}
            ${mensagem ? `<p class="photo-status" role="status">${mensagem}</p>` : ""}`;
    }

    async function enviarFoto(arquivo) {
        if (!arquivo) return;
        if (!arquivo.type.startsWith("image/")) {
            renderPhoto("Escolha um arquivo de imagem (JPG, PNG ou WebP).");
            return;
        }
        renderPhoto("Enviando…");
        photoBox.classList.add("is-busy");
        try {
            const r = await SmartAPI.uploadImage(product.code, arquivo);
            product.image = r.versao;
            renderPhoto();
        } catch (error) {
            renderPhoto(F.escapeHtml(error.message));
        } finally {
            photoBox.classList.remove("is-busy");
        }
    }

    if (podeEditar) {
        photoBox.addEventListener("change", e => {
            if (e.target.matches("[data-photo-input]")) enviarFoto(e.target.files[0]);
        });
        photoBox.addEventListener("click", async e => {
            if (e.target.closest("[data-photo-remove]")) {
                if (!confirm("Remover a foto deste produto?")) return;
                try {
                    await SmartAPI.removeImage(product.code);
                    product.image = 0;
                    renderPhoto();
                } catch (error) {
                    renderPhoto(F.escapeHtml(error.message));
                }
                return;
            }
            if (e.target.closest(".photo-frame") && !product.image) {
                photoBox.querySelector("[data-photo-input]").click();
            }
        });
        photoBox.addEventListener("keydown", e => {
            if ((e.key === "Enter" || e.key === " ") && e.target.matches(".photo-frame")) {
                e.preventDefault();
                photoBox.querySelector("[data-photo-input]").click();
            }
        });
        ["dragenter", "dragover"].forEach(tipo => photoBox.addEventListener(tipo, e => {
            e.preventDefault();
            photoBox.classList.add("is-dragging");
        }));
        ["dragleave", "drop"].forEach(tipo => photoBox.addEventListener(tipo, e => {
            e.preventDefault();
            photoBox.classList.remove("is-dragging");
        }));
        photoBox.addEventListener("drop", e => enviarFoto(e.dataTransfer.files[0]));
        // Colar uma imagem (Ctrl + V) também envia
        document.addEventListener("paste", e => {
            const item = [...(e.clipboardData?.items || [])].find(i => i.type.startsWith("image/"));
            if (item) enviarFoto(item.getAsFile());
        });
    }

    renderPhoto();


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
