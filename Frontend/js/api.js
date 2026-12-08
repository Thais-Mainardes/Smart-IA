// =========================================
// SMART STOCK MANAGER
// API.JS — acesso ao banco de dados
// =========================================
//
// Todas as telas leem e gravam por aqui. Com o servidor Python ligado,
// os dados vêm do banco (ai/data/smart_stock.db). Desligado, as telas
// mostram a cópia de data/base.js, somente para leitura.

(function () {

    const API_URL =
        window.SMART_AI_URL ||
        // Live Server (porta 5500) ou arquivo aberto direto → servidor local;
        // servido pelo próprio Flask ou em deploy → mesma origem.
        (location.protocol === "file:" || /^55\d\d$/.test(location.port) ? "http://127.0.0.1:5000" : "");

    const MOVEMENT_TYPES = [
        "Entrada (Compra)",
        "Devolução Cliente",
        "Saída (Venda)",
        "Saída (Uso Interno)",
        "Ajuste (Inventário)"
    ];

    const UNITS = ["UN", "CX", "PCT", "FD", "RL", "JG", "PAR", "GL", "KG", "L", "M"];

    const STATUS = {
        normal: { label: "Normal", badge: "status-normal" },
        warning: { label: "Estoque baixo", badge: "status-warning" },
        low: { label: "Crítico", badge: "status-low" }
    };


    // =========================================
    // FORMATAÇÃO
    // =========================================

    const money = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
    const number = new Intl.NumberFormat("pt-BR");

    function escapeHtml(text) {
        return String(text ?? "").replace(/[&<>"']/g, c => ({
            "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;"
        }[c]));
    }

    // "2026-11-17 16:52:00" → Date
    function parseDateTime(text) {
        const [day, time = "00:00:00"] = String(text).split(" ");
        const [y, m, d] = day.split("-").map(Number);
        const [hh, mm] = time.split(":").map(Number);
        return new Date(y, m - 1, d, hh, mm);
    }

    function formatDate(text) {
        const date = parseDateTime(text);
        return date.toLocaleDateString("pt-BR");
    }

    function formatDateTime(text) {
        const date = parseDateTime(text);
        return `${date.toLocaleDateString("pt-BR")} ${date.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}`;
    }


    // =========================================
    // STATUS (mesma regra das views do banco)
    // =========================================

    function statusKey(stock, minimum) {
        if (stock <= minimum * 0.35) {
            return "low";
        }
        if (stock <= minimum) {
            return "warning";
        }
        return "normal";
    }

    function statusBadge(key) {
        const info = STATUS[key] || STATUS.normal;
        return `<span class="status ${info.badge}">${info.label}</span>`;
    }


    // =========================================
    // FORMATO USADO PELAS TELAS
    // =========================================

    function toProduct(p) {
        return {
            code: p.sku,
            name: p.produto,
            category: p.categoria,
            unit: p.unidade,
            supplierId: p.id_fornecedor_padrao,
            supplier: p.fornecedor,
            leadTime: p.lead_time_dias,
            location: p.localizacao || "",
            stock: Number(p.estoque_atual),
            minimumStock: Number(p.estoque_minimo),
            maximumStock: Number(p.estoque_maximo),
            cost: Number(p.custo_unitario_brl),
            price: Number(p.preco_venda_brl),
            status: p.status || statusKey(Number(p.estoque_atual), Number(p.estoque_minimo)),
            reorder: Number(p.sugestao_compra || 0),
            stockValue: Number(p.valor_estoque_brl || p.estoque_atual * p.custo_unitario_brl),
            raw: p
        };
    }

    function toMovement(m) {
        const signed = Number(m.quantidade);
        const when = parseDateTime(m.data_hora);

        return {
            id: m.id_movimentacao,
            dateTime: m.data_hora,
            when: { year: when.getFullYear(), month: when.getMonth(), day: when.getDate() },
            productCode: m.sku,
            product: m.produto,
            category: m.categoria,
            kind: m.tipo_movimentacao,
            type: signed >= 0 ? "Entrada" : "Saída",
            quantity: Math.abs(signed),
            signedQuantity: signed,
            unit: m.unidade,
            unitValue: Number(m.valor_unitario_brl),
            total: Number(m.valor_total_brl),
            document: m.documento_ref || "",
            partner: m.parceiro_origem_destino || "",
            responsible: m.responsavel || ""
        };
    }

    function toSupplier(f) {
        return {
            id: f.id_fornecedor,
            name: f.razao_social,
            cnpj: f.cnpj,
            contact: f.contato_principal || "",
            phone: f.telefone || "",
            email: f.email || "",
            city: f.cidade_uf || "",
            leadTime: Number(f.lead_time_dias),
            products: Number(f.total_produtos || 0)
        };
    }


    // =========================================
    // CHAMADAS
    // =========================================

    let online = null;

    // ---------- Sessão ----------

    const TOKEN_KEY = "ssm-token";
    const USER_KEY = "ssm-usuario";
    const COPY_KEY = "ssm-copia";

    function storage() {
        try {
            return window.localStorage;
        } catch (error) {
            return null;
        }
    }

    const session = {
        token: () => storage()?.getItem(TOKEN_KEY) || "",
        user: () => {
            try {
                return JSON.parse(storage()?.getItem(USER_KEY) || "null");
            } catch (error) {
                return null;
            }
        },
        save(token, user) {
            storage()?.setItem(TOKEN_KEY, token);
            storage()?.setItem(USER_KEY, JSON.stringify(user));
            sessionStorage.removeItem(COPY_KEY);
        },
        clear() {
            storage()?.removeItem(TOKEN_KEY);
            storage()?.removeItem(USER_KEY);
            sessionStorage.removeItem("smart-ai-conversa");
        },
        useCopy: () => sessionStorage.setItem(COPY_KEY, "1"),
        isCopy: () => sessionStorage.getItem(COPY_KEY) === "1"
    };

    function goToLogin(message) {
        session.clear();
        if (!/login\.html$/.test(location.pathname)) {
            const next = encodeURIComponent(location.pathname.split("/").pop() + location.search);
            location.href = `login.html?next=${next}` + (message ? `&msg=${encodeURIComponent(message)}` : "");
        }
    }

    async function request(path, options = {}, { raw = false } = {}) {
        let response;
        const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
        if (options.body instanceof FormData) {
            delete headers["Content-Type"];   // o navegador define o boundary do multipart
        }

        if (session.token()) {
            headers.Authorization = `Bearer ${session.token()}`;
        }

        try {
            response = await fetch(API_URL + path, { ...options, headers });
        } catch (error) {
            online = false;
            const offline = new Error(
                "O servidor está desligado. Abra um terminal na pasta ai e rode: python server.py"
            );
            offline.offline = true;
            throw offline;
        }

        online = true;

        const publica = path.startsWith("/api/login") || path.startsWith("/api/senha/");

        if (response.status === 401 && !publica) {
            const data = await response.json().catch(() => ({}));
            goToLogin(data.erro);
            throw new Error(data.erro || "Entre no sistema para continuar.");
        }

        // Primeiro acesso ou senha temporária: só libera depois de trocar a senha
        if (response.status === 403 && !publica) {
            const data = await response.clone().json().catch(() => ({}));
            if (data.trocar_senha && !/conta\.html$/.test(location.pathname)) {
                location.href = "conta.html?trocar=1";
                throw new Error(data.erro);
            }
        }

        if (raw && response.ok) {
            return response;
        }

        const data = await response.json().catch(() => ({}));

        if (!response.ok) {
            throw new Error(data.erro || `Erro ${response.status}`);
        }

        return data;
    }

    // Baixa um arquivo protegido (PDF/Excel) usando o token.
    async function download(path, fallbackName) {
        const response = await request(path, { method: "GET" }, { raw: true });
        const blob = await response.blob();
        const header = response.headers.get("Content-Disposition") || "";
        const name = (header.match(/filename="([^"]+)"/) || [])[1] || fallbackName;

        const link = document.createElement("a");
        link.href = URL.createObjectURL(blob);
        link.download = name;
        document.body.appendChild(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(link.href), 2000);
    }

    function fromRaw(raw) {
        Object.assign(imageVersions, raw.imagens || {});
        return {
            products: (raw.produtos || []).map(p => ({ ...toProduct(p), image: imageVersions[p.sku] || 0 })),
            suppliers: (raw.fornecedores || []).map(toSupplier),
            movements: (raw.movimentacoes || []).map(toMovement)
        };
    }

    // Carrega produtos, fornecedores e movimentações.
    // { online: true } vem do banco; { online: false } vem da cópia.
    async function load() {
        try {
            const raw = await request("/api/dados");
            return { online: true, ...fromRaw(raw) };
        } catch (error) {
            if (!error.offline) {
                throw error;
            }
            const copy = window.SMART_STOCK_BASE || {};
            return { online: false, copyDate: copy.geradoEm, ...fromRaw(copy) };
        }
    }

    function send(method, path, body) {
        return request(path, { method, body: JSON.stringify(body) });
    }


    // =========================================
    // AVISO DE MODO SEM SERVIDOR
    // =========================================

    function showOfflineBanner(copyDate) {
        if (document.querySelector(".offline-banner")) {
            return;
        }

        const banner = document.createElement("div");
        banner.className = "offline-banner";
        banner.setAttribute("role", "status");
        banner.innerHTML =
            `<strong>Servidor desligado.</strong> Mostrando a cópia do banco` +
            (copyDate ? ` de ${escapeHtml(formatDateTime(copyDate))}` : "") +
            `, somente para leitura. Para cadastrar e registrar, rode <code>python server.py</code> na pasta <code>ai</code>.`;

        const page = document.querySelector(".page-main, .dash-hero");
        if (page) {
            page.parentNode.insertBefore(banner, page);
        } else {
            document.body.prepend(banner);
        }
    }


    window.SmartAPI = {
        load,
        isOnline: () => online,
        showOfflineBanner,

        createProduct: data => send("POST", "/api/produtos", data).then(toProduct),
        updateProduct: (sku, data) => send("PUT", `/api/produtos/${encodeURIComponent(sku)}`, data).then(toProduct),
        deleteProduct: sku => send("DELETE", `/api/produtos/${encodeURIComponent(sku)}`),
        createMovement: data => send("POST", "/api/movimentacoes", data).then(toMovement),
        createSupplier: data => send("POST", "/api/fornecedores", data).then(toSupplier),
        insights: () => request("/api/insights"),

        session,
        goToLogin,
        download,
        request,
        status: () => request("/api/status"),
        login: (email, senha) => send("POST", "/api/login", { email, senha }),
        me: () => request("/api/me"),
        changePassword: (senha_atual, nova_senha) => send("POST", "/api/me/senha", { senha_atual, nova_senha }),
        endSessions: () => send("POST", "/api/me/encerrar-sessoes", {}),
        logout: () => send("POST", "/api/logout", {}),
        forgotPassword: email => send("POST", "/api/senha/esqueci", { email }),
        resetPassword: (token, nova_senha) => send("POST", "/api/senha/redefinir", { token, nova_senha }),
        users: () => request("/api/usuarios"),
        createUser: data => send("POST", "/api/usuarios", data),
        updateUser: (id, data) => send("PUT", `/api/usuarios/${id}`, data),
        resetUserPassword: id => send("POST", `/api/usuarios/${id}/redefinir-senha`, {}),
        anonymizeUser: id => send("POST", `/api/usuarios/${id}/anonimizar`, {}),
        audit: params => request(`/api/auditoria?${new URLSearchParams(params)}`),
        backups: () => request("/api/admin/backups"),
        createBackup: () => send("POST", "/api/admin/backups", {}),

        forecast: () => request("/api/previsao"),
        orders: () => request("/api/pedidos"),
        orderSuggestions: () => request("/api/pedidos/sugestoes"),
        generateOrders: fornecedores => send("POST", "/api/pedidos/gerar", { fornecedores }),
        createOrder: data => send("POST", "/api/pedidos", data),
        orderAction: (id, action) => send("POST", `/api/pedidos/${encodeURIComponent(id)}/${action}`, {}),
        reports: () => request("/api/relatorios"),
        uploadImage: (sku, arquivo) => {
            const dados = new FormData();
            dados.append("imagem", arquivo);
            return request(`/api/imagens/produtos/${encodeURIComponent(sku)}`, { method: "PUT", body: dados })
                .then(r => { imageVersions[sku] = r.versao; return r; });
        },
        removeImage: sku => request(`/api/imagens/produtos/${encodeURIComponent(sku)}`, { method: "DELETE" })
            .then(r => { delete imageVersions[sku]; return r; }),
        supplierPanel: id => request(`/api/painel/fornecedores/${encodeURIComponent(id)}`),
        importProducts: (arquivo, confirmar) => {
            const dados = new FormData();
            dados.append("arquivo", arquivo);
            return request(`/api/planilhas/produtos${confirmar ? "?confirmar=1" : ""}`, { method: "POST", body: dados });
        }
    };

    // =========================================
    // FOTOS DOS PRODUTOS
    // =========================================

    const imageVersions = {};   // { sku: versão } vem junto com /api/dados

    function imageUrl(sku, version, mini) {
        return `${API_URL}/api/imagens/produtos/${encodeURIComponent(sku)}?${mini ? "tam=mini&" : ""}v=${version}`;
    }

    // Ícone por categoria (quando o produto não tem foto)
    const CATEGORY_ICONS = [
        [/eletr|hardware|perif|ti\b/i, '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8"/><path d="M12 16v4"/>'],
        [/rede|conect/i, '<rect x="9" y="3" width="6" height="5" rx="1"/><rect x="3" y="16" width="6" height="5" rx="1"/><rect x="15" y="16" width="6" height="5" rx="1"/><path d="M12 8v4M6 16v-4h12v4"/>'],
        [/embalag|log[ií]st/i, '<path d="M21 8l-9-5-9 5 9 5 9-5z"/><path d="M3 8v8l9 5 9-5V8"/><path d="M12 13v8"/>'],
        [/escrit|papel|office/i, '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6"/><path d="M8 13h8M8 17h5"/>'],
        [/mobili/i, '<path d="M6 10V5a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v5"/><path d="M4 10h16v5H4z"/><path d="M6 15v5M18 15v5"/>'],
        [/ferrament|manuten/i, '<path d="M14.7 6.3a4 4 0 0 0-5.4 5.2L3 17.8V21h3.2l6.3-6.3a4 4 0 0 0 5.2-5.4l-2.6 2.6-2.4-.6-.6-2.4z"/>'],
        [/higien|limpez/i, '<path d="M9 3h6v4H9z"/><path d="M8 7h8l1 4v9a1 1 0 0 1-1 1H8a1 1 0 0 1-1-1v-9z"/><path d="M15 3l3-1"/>'],
        [/epi|segur/i, '<path d="M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6l8-3z"/>']
    ];

    function categoryHue(category) {
        let h = 0;
        for (const ch of String(category || "")) h = (h * 31 + ch.charCodeAt(0)) % 360;
        return h;
    }

    // Miniatura: foto quando houver; senão, ícone da categoria em cor própria
    function thumb(product, size = "sm") {
        const sku = product.code || product.sku;
        const category = product.category || product.categoria || "";
        const name = product.name || product.produto || "";
        const version = product.image ?? imageVersions[sku];
        if (version) {
            return `<span class="thumb thumb-${size}"><img src="${imageUrl(sku, version, size !== "lg")}" alt="" loading="lazy" decoding="async"></span>`;
        }
        const icon = (CATEGORY_ICONS.find(([re]) => re.test(category)) || [null, CATEGORY_ICONS[2][1]])[1];
        return `<span class="thumb thumb-${size} thumb-empty" style="--h:${categoryHue(category)}" title="${escapeHtml(category)}" aria-hidden="true">` +
            `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${icon}</svg></span>`;
    }

    // Linha de "nada por aqui" com orientação do que fazer
    function emptyRow(colspan, titulo, texto = "", acao = "") {
        return `<tr class="empty-row"><td colspan="${colspan}">
            <div class="empty-state">
                <svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 8l-9-5-9 5 9 5 9-5z"/><path d="M3 8v8l9 5 9-5V8"/></svg>
                <strong>${titulo}</strong>
                ${texto ? `<span>${texto}</span>` : ""}
                ${acao}
            </div>
        </td></tr>`;
    }

    const LIMPAR = '<button type="button" class="btn-secondary btn-sm" data-limpar-filtros>Limpar filtros</button>';

    // Estilo único dos gráficos (Chart.js) em todas as telas, nos dois temas
    function chartDefaults() {
        if (typeof Chart === "undefined") return;
        const css = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim()
            || getComputedStyle(document.body).getPropertyValue(name).trim();
        const d = Chart.defaults;
        d.color = css("--dash-muted");
        d.borderColor = css("--dash-grid-line");
        d.font.family = '"Inter", "Segoe UI", system-ui, -apple-system, Arial, sans-serif';
        d.font.size = 12;
        d.maintainAspectRatio = false;
        d.animation.duration = matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 450;
        d.elements.line.tension = 0.3;
        d.elements.line.borderWidth = 2;
        d.elements.point.radius = 0;
        d.elements.point.hoverRadius = 4;
        d.elements.point.hitRadius = 8;
        d.elements.bar.borderRadius = 4;
        d.plugins.legend.labels.usePointStyle = true;
        d.plugins.legend.labels.boxWidth = 8;
        d.plugins.legend.labels.boxHeight = 8;
        d.plugins.legend.labels.padding = 14;
        const t = d.plugins.tooltip;
        t.backgroundColor = css("--dash-panel");
        t.titleColor = css("--dash-text");
        t.bodyColor = css("--dash-text");
        t.borderColor = css("--dash-panel-border");
        t.borderWidth = 1;
        t.padding = 10;
        t.cornerRadius = 8;
        t.usePointStyle = true;
        t.boxPadding = 4;
        t.titleFont = { weight: "600" };
        d.interaction.mode = "index";
        d.interaction.intersect = false;
    }

    window.SmartFormat = {
        thumb,
        imageUrl,
        chartDefaults,
        emptyRow,
        LIMPAR,
        money: value => money.format(Number(value) || 0),
        number: value => number.format(Number(value) || 0),
        date: formatDate,
        dateTime: formatDateTime,
        escapeHtml,
        statusKey,
        statusBadge,
        STATUS,
        MOVEMENT_TYPES,
        UNITS
    };

})();
