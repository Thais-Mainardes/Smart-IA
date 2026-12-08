// =========================================
// SMART STOCK MANAGER
// DASHBOARD.JS — painel de análise do estoque
// =========================================

(async function () {

    const F = window.SmartFormat;

    const MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
    const MONTH_NAMES = [
        "janeiro", "fevereiro", "março", "abril", "maio", "junho",
        "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"
    ];
    const capital = text => text.charAt(0).toUpperCase() + text.slice(1);


    // =========================================
    // DADOS
    // =========================================

    const data = await SmartAPI.load();

    if (!data.online) {
        SmartAPI.showOfflineBanner(data.copyDate);
    }

    const products = data.products;
    const movements = data.movements;
    const byCode = new Map(products.map(p => [p.code, p]));

    const sum = (list, type) => list
        .filter(m => m.type === type)
        .reduce((total, m) => total + m.quantity, 0);

    const cssVar = name => getThemeColor(name);


    // =========================================
    // FILTROS (ANO E MÊS)
    // =========================================

    const yearSelect = document.getElementById("filter-year");
    const monthSelect = document.getElementById("filter-month");

    // O painel abre no último mês com movimentação (um mês sem lançamentos mostraria tudo zerado).
    const latest = movements.reduce((max, m) => (m.dateTime > max ? m.dateTime : max), "");
    const today = latest ? new Date(latest.replace(" ", "T")) : new Date();

    const years = [...new Set([today.getFullYear(), ...movements.map(m => m.when.year)])].sort((a, b) => b - a);

    years.forEach(year => yearSelect.add(new Option(year, year)));
    MONTHS.forEach((label, index) => monthSelect.add(new Option(label, index)));

    yearSelect.value = today.getFullYear();
    monthSelect.value = today.getMonth();

    yearSelect.addEventListener("change", render);
    monthSelect.addEventListener("change", render);


    // =========================================
    // GRÁFICOS
    // =========================================

    const charts = {};

    function makeChart(id, config) {
        if (typeof Chart === "undefined") {
            return;
        }

        if (charts[id]) {
            charts[id].destroy();
        }

        charts[id] = new Chart(document.getElementById(id), config);
    }

    function applyChartDefaults() {
        if (typeof Chart === "undefined") {
            return;
        }

        F.chartDefaults();
        Chart.defaults.plugins.legend.display = false;
    }

    // Valores escritos nas barras: "end" (fim da barra horizontal) ou "top".
    function valueLabels(formatter, position = "end") {
        return {
            id: "valueLabels",
            afterDatasetsDraw(chart) {
                const { ctx } = chart;

                ctx.save();
                ctx.font = `700 11px ${cssVar("--font-sans")}`;
                ctx.fillStyle = cssVar("--dash-text");

                chart.data.datasets.forEach((dataset, datasetIndex) => {
                    const meta = chart.getDatasetMeta(datasetIndex);

                    if (meta.hidden) {
                        return;
                    }

                    meta.data.forEach((element, index) => {
                        const value = dataset.data[index];

                        if (value === null || value === undefined || value === 0) {
                            return;
                        }

                        const text = formatter(value);

                        if (position === "end") {
                            ctx.textAlign = "left";
                            ctx.textBaseline = "middle";
                            ctx.fillText(text, element.x + 6, element.y);
                        } else {
                            const up = value >= 0;
                            ctx.textAlign = "center";
                            ctx.textBaseline = up ? "bottom" : "top";
                            ctx.fillText(text, element.x, element.y + (up ? -4 : 4));
                        }
                    });
                });

                ctx.restore();
            }
        };
    }

    function legendHtml(title, items) {
        return (title ? `<strong>${F.escapeHtml(title)}</strong>` : "") + items.map(item =>
            `<span><i style="background:${item.color}"></i>${F.escapeHtml(item.label)}</span>`
        ).join("");
    }


    // =========================================
    // SELETOR DE PRODUTO
    // =========================================

    const productInput = document.getElementById("product-select");

    document.getElementById("product-options").innerHTML = products
        .map(p => `<option value="${p.code} · ${F.escapeHtml(p.name)}"></option>`).join("");

    const firstCritical = [...products]
        .filter(p => p.status === "low")
        .sort((a, b) => a.stock / Math.max(a.minimumStock, 1) - b.stock / Math.max(b.minimumStock, 1))[0];

    let selectedProduct = firstCritical || products[0];

    if (selectedProduct) {
        productInput.value = `${selectedProduct.code} · ${selectedProduct.name}`;
    }

    productInput.addEventListener("change", () => {
        const code = productInput.value.split("·")[0].trim().toUpperCase();
        const found = byCode.get(code);

        if (found) {
            selectedProduct = found;
            renderProductChart();
        }
    });

    productInput.addEventListener("focus", () => productInput.select());

    function renderProductChart() {
        const product = selectedProduct;
        const year = Number(yearSelect.value);

        if (!product) {
            return;
        }

        document.getElementById("product-info").innerHTML =
            `Estoque atual <strong>${F.number(product.stock)} ${product.unit}</strong> · ` +
            `mín. ${F.number(product.minimumStock)} · máx. ${F.number(product.maximumStock)} · ` +
            F.STATUS[product.status].label +
            (product.reorder ? ` · comprar <strong>${F.number(product.reorder)}</strong>` : "");

        document.getElementById("stock-title").textContent =
            `Movimentação mensal · ${product.name} (${year})`;

        const ofProduct = movements.filter(m => m.productCode === product.code && m.when.year === year);
        const monthly = type => MONTHS.map((_, index) =>
            sum(ofProduct.filter(m => m.when.month === index), type)
        );

        const entries = monthly("Entrada");
        const exits = monthly("Saída").map(value => -value);

        document.getElementById("stock-legend").innerHTML = legendHtml("", [
            { label: "Entradas", color: cssVar("--dash-series-1") },
            { label: "Saídas", color: cssVar("--dash-series-2") }
        ]);

        makeChart("stock-chart", {
            type: "bar",
            data: {
                labels: MONTHS.map(capital),
                datasets: [
                    { label: "Entradas", data: entries, backgroundColor: cssVar("--dash-series-1"), borderRadius: 4, maxBarThickness: 34 },
                    { label: "Saídas", data: exits, backgroundColor: cssVar("--dash-series-2"), borderRadius: 4, maxBarThickness: 34 }
                ]
            },
            options: {
                layout: { padding: { top: 20, bottom: 6 } },
                scales: {
                    x: { stacked: true, grid: { display: false } },
                    y: {
                        stacked: true,
                        ticks: { precision: 0, callback: value => F.number(Math.abs(value)) },
                        title: { display: true, text: product.unit }
                    }
                },
                plugins: {
                    tooltip: {
                        callbacks: {
                            title: items => capital(MONTH_NAMES[items[0].dataIndex]),
                            label: item => `${item.dataset.label}: ${F.number(Math.abs(item.raw))} ${product.unit}`
                        }
                    }
                }
            },
            plugins: [valueLabels(value => F.number(Math.abs(value)), "top")]
        });
    }


    // =========================================
    // RENDERIZAÇÃO
    // =========================================

    function setDelta(element, current, previous, upIsGood) {
        element.classList.remove("is-up", "is-down");

        if (!previous) {
            element.textContent = "sem base no mês anterior";
            return;
        }

        const change = ((current - previous) / previous) * 100;
        const good = change >= 0 ? upIsGood : !upIsGood;

        element.textContent = `${change >= 0 ? "↑" : "↓"} ${Math.abs(change).toLocaleString("pt-BR", { maximumFractionDigits: 1 })}% vs mês ant.`;
        element.classList.add(good ? "is-up" : "is-down");
    }

    let aiInsights = null;

    function render() {
        applyChartDefaults();

        const year = Number(yearSelect.value);
        const month = Number(monthSelect.value);

        const ofYear = movements.filter(m => m.when.year === year);
        const ofMonth = ofYear.filter(m => m.when.month === month);
        const prevYear = month === 0 ? year - 1 : year;
        const prevMonth = month === 0 ? 11 : month - 1;
        const ofPrevious = movements.filter(m => m.when.year === prevYear && m.when.month === prevMonth);

        const totalStock = products.reduce((t, p) => t + p.stock, 0);
        const stockValue = products.reduce((t, p) => t + p.stock * p.cost, 0);
        const saleValue = products.reduce((t, p) => t + p.stock * p.price, 0);
        const critical = products.filter(p => p.status === "low");
        const low = products.filter(p => p.status === "warning");


        // ---------- KPIs ----------

        document.getElementById("kpi-stock").textContent = F.number(totalStock);
        document.getElementById("kpi-stock-note").textContent = `em ${F.number(products.length)} produtos`;

        document.getElementById("kpi-value").textContent =
            stockValue >= 1e6 ? `R$ ${(stockValue / 1e6).toLocaleString("pt-BR", { maximumFractionDigits: 2 })} mi` : F.money(stockValue);
        document.getElementById("kpi-value-note").textContent =
            `a custo · ${F.money(saleValue)} a preço de venda`;

        const monthEntries = sum(ofMonth, "Entrada");
        const monthExits = sum(ofMonth, "Saída");

        document.getElementById("kpi-entries").textContent = F.number(monthEntries);
        setDelta(document.getElementById("kpi-entries-delta"), monthEntries, sum(ofPrevious, "Entrada"), true);

        document.getElementById("kpi-exits").textContent = F.number(monthExits);
        setDelta(document.getElementById("kpi-exits-delta"), monthExits, sum(ofPrevious, "Saída"), false);

        document.getElementById("kpi-low").textContent = F.number(critical.length + low.length);
        const lowNote = document.getElementById("kpi-low-note");
        lowNote.innerHTML = `<a href="products.html?status=low">${critical.length} críticos</a> · ${low.length} com estoque baixo`;
        lowNote.className = "kpi-delta " + (critical.length ? "is-down" : "is-up");


        // ---------- Matriz: variação mensal das saídas por categoria ----------

        const categories = [...new Set(products.map(p => p.category))].sort();
        const lastMonth = year < today.getFullYear() ? 11 : year > today.getFullYear() ? -1 : today.getMonth();

        const exitsOf = (category, y, m) => sum(
            movements.filter(mv => mv.category === category && mv.when.year === y && mv.when.month === m),
            "Saída"
        );

        const header = `
            <thead>
                <tr><th class="row-head">Ano</th><th colspan="12">${year}</th></tr>
                <tr><th class="row-head">Categoria</th>${MONTH_NAMES.map(n => `<th>${capital(n)}</th>`).join("")}</tr>
            </thead>`;

        const body = categories.map(category => {
            const cells = MONTHS.map((_, index) => {
                const selected = index === month ? " is-selected" : "";

                if (index > lastMonth) {
                    return `<td class="is-empty${selected}"></td>`;
                }

                const current = exitsOf(category, year, index);
                const previous = index === 0 ? exitsOf(category, year - 1, 11) : exitsOf(category, year, index - 1);

                if (!previous) {
                    return `<td class="is-empty${selected}" title="${current ? `${current} saídas; sem saídas no mês anterior` : "Sem saídas"}">–</td>`;
                }

                const change = ((current - previous) / previous) * 100;
                const tone = change < 0 ? "is-down" : change > 100 ? "is-spike" : "is-up";
                const text = change.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + "%";

                return `<td class="${tone}${selected}" title="${F.escapeHtml(category)}: ${current} saídas (mês anterior: ${previous})">${text}</td>`;
            }).join("");

            return `<tr><th>${F.escapeHtml(category)}</th>${cells}</tr>`;
        }).join("");

        document.getElementById("growth-matrix").innerHTML = header + `<tbody>${body}</tbody>`;


        // ---------- Entradas x saídas por categoria ----------

        const colors = [cssVar("--dash-series-1"), cssVar("--dash-series-2")];

        document.getElementById("category-legend").innerHTML = legendHtml(String(year), [
            { label: "Entradas", color: colors[0] },
            { label: "Saídas", color: colors[1] }
        ]);

        const shortName = name => name.length > 22 ? name.slice(0, 21) + "…" : name;

        makeChart("category-chart", {
            type: "bar",
            data: {
                labels: categories.map(shortName),
                datasets: ["Entrada", "Saída"].map((type, i) => ({
                    label: type === "Entrada" ? "Entradas" : "Saídas",
                    data: categories.map(c => sum(ofYear.filter(m => m.category === c), type)),
                    backgroundColor: colors[i],
                    borderRadius: 3,
                    barThickness: 10
                }))
            },
            options: {
                indexAxis: "y",
                layout: { padding: { right: 44 } },
                scales: {
                    x: { beginAtZero: true, ticks: { precision: 0 } },
                    y: { grid: { display: false } }
                }
            },
            plugins: [valueLabels(value => F.number(value), "end")]
        });


        // ---------- Top 10 produtos por saídas ----------

        const exitsByProduct = new Map();
        ofYear.filter(m => m.type === "Saída").forEach(m => {
            exitsByProduct.set(m.productCode, (exitsByProduct.get(m.productCode) || 0) + m.quantity);
        });

        const top = [...exitsByProduct.entries()].sort((a, b) => b[1] - a[1]).slice(0, 10);

        document.getElementById("product-legend").innerHTML = legendHtml(String(year), [
            { label: "Itens que saíram (venda + uso interno)", color: colors[0] }
        ]);

        makeChart("product-chart", {
            type: "bar",
            data: {
                labels: top.map(([code]) => shortName(byCode.get(code)?.name || code)),
                datasets: [{
                    data: top.map(([, total]) => total),
                    backgroundColor: colors[0],
                    borderRadius: 3,
                    barThickness: 14
                }]
            },
            options: {
                indexAxis: "y",
                layout: { padding: { right: 40 } },
                scales: {
                    x: { beginAtZero: true, ticks: { precision: 0 } },
                    y: { grid: { display: false } }
                },
                plugins: {
                    tooltip: {
                        callbacks: {
                            title: items => byCode.get(top[items[0].dataIndex][0])?.name || "",
                            label: item => `${F.number(item.raw)} ${byCode.get(top[item.dataIndex][0])?.unit || ""} saíram`
                        }
                    }
                },
                onClick: (_event, elements) => {
                    if (elements.length) {
                        selectedProduct = byCode.get(top[elements[0].index][0]);
                        productInput.value = `${selectedProduct.code} · ${selectedProduct.name}`;
                        renderProductChart();
                    }
                }
            },
            plugins: [valueLabels(value => F.number(value), "end")]
        });


        // ---------- Movimentação do produto escolhido ----------

        renderProductChart();


        // ---------- Insights locais ----------

        const categoryValue = {};
        products.forEach(p => {
            categoryValue[p.category] = (categoryValue[p.category] || 0) + p.stock * p.cost;
        });
        const topCategory = Object.keys(categoryValue).sort((a, b) => categoryValue[b] - categoryValue[a])[0];

        const reorderCost = [...critical, ...low].reduce((t, p) => t + p.reorder * p.cost, 0);

        const localInsights = [
            {
                icon: "!",
                html: `<strong>${critical.length} produtos críticos e ${low.length} com estoque baixo.</strong> ` +
                    `Repor tudo até o máximo custaria cerca de ${F.money(reorderCost)}.`
            },
            {
                icon: "▣",
                html: topCategory
                    ? `<strong>${F.escapeHtml(topCategory)}</strong> concentra ${Math.round((categoryValue[topCategory] / Math.max(stockValue, 1)) * 100)}% do valor do estoque.`
                    : "Nenhum produto cadastrado."
            },
            {
                icon: "↗",
                html: `Em ${year}: <strong>${F.number(sum(ofYear, "Entrada"))}</strong> itens entraram e <strong>${F.number(sum(ofYear, "Saída"))}</strong> saíram.`
            }
        ];

        renderInsights(aiInsights || localInsights);
    }


    // =========================================
    // INSIGHTS DA IA (servidor Python)
    // =========================================

    function renderInsights(list) {
        document.getElementById("insights").innerHTML = list.map(insight => `
            <div class="insight">
                <span class="insight-icon" aria-hidden="true">${insight.icon}</span>
                <p>${insight.html}</p>
            </div>
        `).join("");
    }

    async function loadAIInsights() {
        if (!data.online) {
            return;
        }

        try {
            const result = await SmartAPI.insights();

            if (Array.isArray(result.insights) && result.insights.length) {
                aiInsights = result.insights.map(item => ({
                    icon: F.escapeHtml(item.icone),
                    html: `<strong>${F.escapeHtml(item.titulo)}.</strong> ${F.escapeHtml(item.texto)}`
                }));
                renderInsights(aiInsights);
            }
        } catch (error) {
            // IA indisponível: ficam os insights calculados aqui.
        }
    }

    // =========================================
    // PARA HOJE: o que pede ação agora
    // =========================================

    const curto = valor => (valor >= 1e6 ? `R$ ${F.number(Math.round(valor / 1e4) / 100)} mi`
        : valor >= 1e4 ? `R$ ${F.number(Math.round(valor / 1e3))} mil` : F.money(valor));

    async function loadToday() {
        if (!data.online) return;
        const secao = document.getElementById("hoje");
        secao.hidden = false;
        try {
            const h = await SmartAPI.request("/api/painel/hoje");
            const set = (id, texto) => { document.getElementById(id).textContent = texto; };

            set("hoje-comprar", h.comprar.itens ? `${h.comprar.itens} ${h.comprar.itens === 1 ? "item" : "itens"}` : "Em dia");
            set("hoje-comprar-sub", h.comprar.itens
                ? `${curto(h.comprar.custo_brl)} em ${h.comprar.fornecedores} fornecedor(es) · ${h.comprar.itens_total} no total para repor`
                : `${h.comprar.itens_total} itens para repor nas próximas semanas`);
            secao.querySelector(".is-critico").classList.toggle("is-ok", !h.comprar.itens);

            set("hoje-parado", curto(h.parado.valor_brl));
            set("hoje-parado-sub", `${F.number(h.parado.percentual)}% do estoque · ${h.parado.produtos} produtos sem saída há 60 dias`);

            const e = h.entregas;
            set("hoje-entregas", e.atrasadas ? `${e.atrasadas} atrasada${e.atrasadas > 1 ? "s" : ""}` : e.em_andamento ? "No prazo" : "Nenhuma");
            set("hoje-entregas-sub", e.em_andamento
                ? `${e.em_andamento} pedido(s) em andamento · ${curto(e.valor_em_andamento_brl)}`
                : "Nenhum pedido aberto ou enviado");
            const card = secao.querySelector(".is-info");
            card.classList.toggle("is-critico-texto", e.atrasadas > 0);
        } catch (error) {
            secao.hidden = true;
        }
    }

    document.addEventListener("themechange", render);

    render();
    loadToday();
    loadAIInsights();

})();
