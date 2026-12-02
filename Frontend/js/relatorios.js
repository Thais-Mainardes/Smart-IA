// =========================================
// SMART STOCK MANAGER
// RELATORIOS.JS — curva ABC, giro, cobertura e estoque parado
// =========================================

(async function () {

    const F = window.SmartFormat;
    const el = id => document.getElementById(id);
    const cssVar = name => getThemeColor(name);
    const isoToBr = iso => (iso ? iso.split("-").reverse().join("/") : "—");
    const shortMoney = value => value >= 1e6
        ? `R$ ${(value / 1e6).toLocaleString("pt-BR", { maximumFractionDigits: 2 })} mi`
        : value >= 1e3 ? `R$ ${(value / 1e3).toLocaleString("pt-BR", { maximumFractionDigits: 0 })} mil` : F.money(value);

    let report;

    try {
        report = await SmartAPI.reports();
    } catch (error) {
        document.querySelector(".page-content").innerHTML += `
            <p class="offline-banner"><strong>Esta tela precisa do servidor.</strong> ${F.escapeHtml(error.message)}</p>`;
        document.querySelectorAll(".report-section, .kpi-row, .header-actions").forEach(node => node.hidden = true);
        return;
    }

    const charts = {};

    function makeChart(id, config) {
        if (typeof Chart === "undefined") {
            return;
        }
        if (charts[id]) {
            charts[id].destroy();
        }
        Chart.defaults.color = cssVar("--dash-muted");
        Chart.defaults.borderColor = cssVar("--dash-grid-line");
        Chart.defaults.font.family = cssVar("--font-sans");
        Chart.defaults.font.size = 11;
        Chart.defaults.maintainAspectRatio = false;
        charts[id] = new Chart(el(id), config);
    }


    // ---------- KPIs ----------

    function renderKpis() {
        const abc = report.abc.resumo;
        const idle = report.parado;
        const categories = report.giro.categorias;
        const totalStock = categories.reduce((t, c) => t + c.estoque_brl, 0);
        const totalExits = categories.reduce((t, c) => t + c.saidas_periodo_brl, 0);
        const turnover = totalStock ? (totalExits / totalStock) * (365 / report.giro.janela_dias) : 0;

        el("report-subtitle").textContent = `Referência ${isoToBr(report.data_referencia)} · valores a custo.`;
        el("kpi-stock-value").textContent = shortMoney(report.valor_estoque_brl);
        el("kpi-class-a").textContent = `${abc.A.produtos} produtos`;
        el("kpi-class-a-note").textContent = `${abc.A.percentual_produtos}% dos itens · ${abc.A.percentual_valor}% do consumo`;
        el("kpi-turnover").textContent = `${turnover.toLocaleString("pt-BR", { maximumFractionDigits: 1 })}×`;
        el("kpi-turnover-note").textContent = `por ano · cobertura média ${Math.round(365 / Math.max(turnover, 0.01))} dias`;
        el("kpi-idle").textContent = shortMoney(idle.valor_parado_brl);
        el("kpi-idle-note").textContent = `${idle.percentual_do_estoque}% do estoque sem saída em ${idle.janela_dias} dias`;
        el("kpi-idle-count").textContent = F.number(idle.itens.length);
        el("kpi-idle-count-note").textContent = "com estoque e sem saídas";
    }


    // ---------- Curva ABC ----------

    let abcPage = 1;

    function renderAbc() {
        const items = report.abc.itens;
        const colors = { A: cssVar("--dash-series-1"), B: cssVar("--dash-series-light"), C: cssVar("--dash-grid-line") };

        el("abc-summary").innerHTML = ["A", "B", "C"].map(c => {
            const r = report.abc.resumo[c];
            return `<tr>
                <td><span class="abc-badge abc-${c}">${c}</span></td>
                <td class="num">${r.produtos}</td>
                <td class="num">${r.percentual_produtos}%</td>
                <td class="num">${F.money(r.valor_brl)}</td>
                <td class="num"><strong>${r.percentual_valor}%</strong></td>
            </tr>`;
        }).join("");

        makeChart("abc-chart", {
            data: {
                labels: items.map(i => i.posicao),
                datasets: [
                    {
                        type: "bar",
                        label: "Valor consumido",
                        data: items.map(i => i.valor_consumido_brl),
                        backgroundColor: items.map(i => colors[i.classe]),
                        yAxisID: "y",
                        barPercentage: 1,
                        categoryPercentage: 1
                    },
                    {
                        type: "line",
                        label: "% acumulado",
                        data: items.map(i => i.percentual_acumulado),
                        borderColor: cssVar("--dash-series-2"),
                        borderWidth: 2,
                        pointRadius: 0,
                        yAxisID: "y1"
                    }
                ]
            },
            options: {
                interaction: { mode: "index", intersect: false },
                plugins: {
                    legend: { display: true, position: "top", align: "end", labels: { boxWidth: 10, boxHeight: 10 } },
                    tooltip: {
                        callbacks: {
                            title: ctx => `${items[ctx[0].dataIndex].posicao}º · ${items[ctx[0].dataIndex].produto}`,
                            label: ctx => ctx.dataset.yAxisID === "y"
                                ? `Valor consumido: ${F.money(ctx.raw)} (classe ${items[ctx.dataIndex].classe})`
                                : `Acumulado: ${ctx.raw.toLocaleString("pt-BR")}%`
                        }
                    }
                },
                scales: {
                    x: { title: { display: true, text: "Produtos (do maior para o menor consumo)" }, ticks: { maxTicksLimit: 15 }, grid: { display: false } },
                    y: { beginAtZero: true, ticks: { callback: v => shortMoney(v) } },
                    y1: { position: "right", min: 0, max: 100, ticks: { callback: v => `${v}%` }, grid: { display: false } }
                }
            }
        });

        renderAbcTable();
    }

    function renderAbcTable() {
        const filter = el("abc-filter").value;
        const rows = report.abc.itens.filter(i => !filter || i.classe === filter);
        const view = CrudUI.paginate(rows, abcPage, 20);
        abcPage = view.page;

        el("abc-count").textContent = `${F.number(rows.length)} produtos`;
        el("abc-table").innerHTML = view.items.map(i => `
            <tr>
                <td class="num muted">${i.posicao}</td>
                <td><a class="product-link" href="product.html?code=${encodeURIComponent(i.sku)}">${F.escapeHtml(i.produto)}</a><small class="muted block">${i.sku}</small></td>
                <td class="muted">${F.escapeHtml(i.categoria)}</td>
                <td class="num">${F.money(i.valor_consumido_brl)}</td>
                <td class="num">${i.percentual.toLocaleString("pt-BR")}%</td>
                <td class="num">${i.percentual_acumulado.toLocaleString("pt-BR")}%</td>
                <td><span class="abc-badge abc-${i.classe}">${i.classe}</span></td>
            </tr>`).join("");

        CrudUI.renderPager(el("abc-pager"), abcPage, view.pages, next => {
            abcPage = next;
            renderAbcTable();
        });
    }

    el("abc-filter").addEventListener("input", () => {
        abcPage = 1;
        renderAbcTable();
    });


    // ---------- Giro e cobertura ----------

    function renderTurnover() {
        const categories = report.giro.categorias;
        el("turnover-note").textContent =
            `Giro = custo das saídas nos últimos ${report.giro.janela_dias} dias ÷ valor em estoque, anualizado. ` +
            "Cobertura = dias que o estoque atual dura no ritmo de saída.";

        el("turnover-table").innerHTML = categories.map(c => `
            <tr>
                <td>${F.escapeHtml(c.categoria)}</td>
                <td class="num">${shortMoney(c.estoque_brl)}</td>
                <td class="num">${shortMoney(c.saidas_periodo_brl)}</td>
                <td class="num"><strong>${c.giro_anual === null ? "—" : `${c.giro_anual.toLocaleString("pt-BR")}×`}</strong></td>
                <td class="num">${c.cobertura_dias === null ? "—" : `${c.cobertura_dias} dias`}</td>
            </tr>`).join("");

        makeChart("turnover-chart", {
            type: "bar",
            data: {
                labels: categories.map(c => c.categoria),
                datasets: [{ data: categories.map(c => c.giro_anual), backgroundColor: cssVar("--dash-series-1"), borderRadius: 3, barThickness: 14 }]
            },
            options: {
                indexAxis: "y",
                plugins: { legend: { display: false }, tooltip: { callbacks: { label: ctx => `Giro: ${ctx.raw}× por ano` } } },
                scales: { x: { beginAtZero: true, title: { display: true, text: "vezes por ano" } }, y: { grid: { display: false } } }
            }
        });
    }


    // ---------- Estoque parado ----------

    let idlePage = 1;

    function renderIdle() {
        const idle = report.parado;
        el("idle-note").textContent =
            `${idle.itens.length} produtos com estoque e nenhuma saída nos últimos ${idle.janela_dias} dias, ` +
            `somando ${F.money(idle.valor_parado_brl)} (${idle.percentual_do_estoque}% do estoque). Ordenados pelo valor parado.`;

        const view = CrudUI.paginate(idle.itens, idlePage, 15);
        idlePage = view.page;

        el("idle-table").innerHTML = view.items.length ? view.items.map(i => `
            <tr>
                <td><a class="product-link" href="product.html?code=${encodeURIComponent(i.sku)}">${F.escapeHtml(i.produto)}</a><small class="muted block">${i.sku}</small></td>
                <td class="muted">${F.escapeHtml(i.categoria)}</td>
                <td class="num">${F.number(i.estoque_atual)} <small class="muted">${i.unidade}</small></td>
                <td class="num"><strong>${F.money(i.valor_brl)}</strong></td>
                <td class="nowrap">${i.ultima_saida ? isoToBr(i.ultima_saida) : "nunca"}</td>
                <td class="num">${i.dias_sem_saida ?? "—"}</td>
            </tr>`).join("") : '<tr class="empty-row"><td colspan="6">Nenhum produto parado.</td></tr>';

        CrudUI.renderPager(el("idle-pager"), idlePage, view.pages, next => {
            idlePage = next;
            renderIdle();
        });
    }


    // ---------- Exportação ----------

    el("export-xlsx").addEventListener("click", () =>
        SmartAPI.download("/api/relatorios/exportar.xlsx", "relatorio-estoque.xlsx")
            .catch(error => CrudUI.toast(error.message, "error")));

    el("export-pdf").addEventListener("click", () =>
        SmartAPI.download("/api/relatorios/exportar.pdf", "relatorio-estoque.pdf")
            .catch(error => CrudUI.toast(error.message, "error")));

    function renderAll() {
        renderKpis();
        renderAbc();
        renderTurnover();
        renderIdle();
    }

    document.addEventListener("themechange", renderAll);
    renderAll();

})();
