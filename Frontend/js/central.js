// =========================================
// SMART STOCK MANAGER
// CENTRAL.JS — busca global (Ctrl+K) e notificações
// =========================================

(function () {

    const F = window.SmartFormat;
    const user = SmartAPI.session.user();
    const servidor = !!SmartAPI.session.token();

    const TELAS = [
        ["Dashboard", "index.html", "Indicadores, matriz de saídas e insights"],
        ["Produtos", "products.html", "Catálogo, níveis mínimo e máximo"],
        ["Movimentações", "movements.html", "Entradas, saídas e ajustes"],
        ["Compras", "compras.html", "Previsão, sugestões e pedidos"],
        ["Fornecedores", "suppliers.html", "Parceiros, contatos e prazos"],
        ["Relatórios", "relatorios.html", "Curva ABC, giro e estoque parado"]
    ];

    const NIVEL = { critico: "Crítico", alerta: "Atenção", info: "Informação" };


    // =========================================
    // BUSCA GLOBAL
    // =========================================

    const busca = document.createElement("div");
    busca.className = "cmdk";
    busca.hidden = true;
    busca.innerHTML = `
        <div class="cmdk-fundo" data-fechar></div>
        <div class="cmdk-caixa" role="dialog" aria-modal="true" aria-label="Busca global">
            <label class="cmdk-campo">
                <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>
                <input type="search" placeholder="Buscar produto, fornecedor, pedido ou tela…" autocomplete="off" aria-label="Buscar">
                <kbd>Esc</kbd>
            </label>
            <div class="cmdk-resultados" role="listbox"></div>
            <div class="cmdk-rodape"><span><kbd>↑</kbd><kbd>↓</kbd> navegar</span><span><kbd>Enter</kbd> abrir</span><span><kbd>Ctrl</kbd><kbd>J</kbd> Smart AI</span></div>
        </div>`;
    document.body.appendChild(busca);

    const campo = busca.querySelector("input");
    const resultados = busca.querySelector(".cmdk-resultados");
    let selecionado = 0;
    let espera;
    let ultimaConsulta = 0;

    function local(termo) {
        const t = termo.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
        return [{
            grupo: "Telas",
            itens: TELAS.filter(([n, , d]) => !t || `${n} ${d}`.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().includes(t))
                .map(([titulo, url, detalhe]) => ({ titulo, url, detalhe }))
        }].filter(g => g.itens.length);
    }

    function desenhar(grupos) {
        const itens = grupos.flatMap(g => g.itens);
        selecionado = Math.min(selecionado, Math.max(itens.length - 1, 0));
        let indice = 0;
        resultados.innerHTML = itens.length ? grupos.map(g => `
            <div class="cmdk-grupo">${F.escapeHtml(g.grupo)}</div>
            ${g.itens.map(item => {
                const i = indice++;
                const miniatura = item.sku ? F.thumb({ sku: item.sku, categoria: item.categoria, image: item.imagem }, "xs") : "";
                return `<a class="cmdk-item${i === selecionado ? " is-selected" : ""}${miniatura ? " has-thumb" : ""}" href="${F.escapeHtml(item.url)}" role="option" data-i="${i}">
                    ${miniatura}
                    <strong>${F.escapeHtml(item.titulo)}</strong>
                    <small>${F.escapeHtml(item.detalhe || "")}</small>
                </a>`;
            }).join("")}`).join("")
            : '<p class="cmdk-vazio">Nada encontrado. Tente o nome, o SKU ou o código do fornecedor.</p>';
    }

    async function consultar() {
        const termo = campo.value.trim();
        const numero = ++ultimaConsulta;
        if (!servidor) {
            desenhar(local(termo));
            return;
        }
        try {
            const grupos = await SmartAPI.request(`/api/busca?q=${encodeURIComponent(termo)}`);
            if (numero === ultimaConsulta) {
                desenhar(grupos);
            }
        } catch (erro) {
            desenhar(local(termo));
        }
    }

    function abrirBusca() {
        busca.hidden = false;
        document.body.classList.add("cmdk-aberto");
        campo.value = "";
        selecionado = 0;
        campo.focus();
        consultar();
    }

    function fecharBusca() {
        busca.hidden = true;
        document.body.classList.remove("cmdk-aberto");
    }

    campo.addEventListener("input", () => {
        selecionado = 0;
        clearTimeout(espera);
        espera = setTimeout(consultar, 140);
    });

    campo.addEventListener("keydown", evento => {
        const itens = [...resultados.querySelectorAll(".cmdk-item")];
        if (evento.key === "ArrowDown" || evento.key === "ArrowUp") {
            evento.preventDefault();
            if (!itens.length) return;
            selecionado = (selecionado + (evento.key === "ArrowDown" ? 1 : -1) + itens.length) % itens.length;
            itens.forEach((item, i) => item.classList.toggle("is-selected", i === selecionado));
            itens[selecionado].scrollIntoView({ block: "nearest" });
        }
        if (evento.key === "Enter" && itens[selecionado]) {
            evento.preventDefault();
            location.href = itens[selecionado].getAttribute("href");
        }
    });

    busca.addEventListener("click", evento => {
        if (evento.target.closest("[data-fechar]")) fecharBusca();
    });

    document.addEventListener("keydown", evento => {
        if ((evento.ctrlKey || evento.metaKey) && evento.key.toLowerCase() === "k") {
            evento.preventDefault();
            busca.hidden ? abrirBusca() : fecharBusca();
        }
        if (evento.key === "Escape" && !busca.hidden) fecharBusca();
        // "/" fora de um campo também abre a busca
        if (evento.key === "/" && busca.hidden && !/input|textarea|select/i.test(document.activeElement?.tagName || "")) {
            evento.preventDefault();
            abrirBusca();
        }
    });


    // =========================================
    // NOTIFICAÇÕES
    // =========================================

    const CHAVE_VISTAS = `ssm-avisos-vistos-${user?.id || "copia"}`;
    const painel = document.createElement("section");
    painel.className = "avisos";
    painel.hidden = true;
    painel.setAttribute("aria-label", "Notificações");
    painel.innerHTML = `
        <header class="avisos-topo">
            <strong>Notificações</strong>
            <button type="button" class="link-button" data-marcar>Marcar todas como lidas</button>
        </header>
        <div class="avisos-lista"></div>`;
    document.body.appendChild(painel);

    let avisos = [];

    function vistas() {
        try {
            return new Set(JSON.parse(localStorage.getItem(CHAVE_VISTAS) || "[]"));
        } catch (erro) {
            return new Set();
        }
    }

    function guardarVistas(ids) {
        try {
            localStorage.setItem(CHAVE_VISTAS, JSON.stringify([...ids].slice(-300)));
        } catch (erro) {
            // armazenamento indisponível
        }
    }

    function quando(data) {
        const minutos = Math.round((Date.now() - new Date(data.replace(" ", "T")).getTime()) / 60000);
        if (minutos < 1) return "agora";
        if (minutos < 60) return `há ${minutos} min`;
        if (minutos < 1440) return `há ${Math.round(minutos / 60)} h`;
        return F.dateTime(data).slice(0, 5);
    }

    function desenharAvisos() {
        const lidas = vistas();
        const novas = avisos.filter(a => !lidas.has(a.id)).length;
        document.querySelectorAll(".dash-bell-badge").forEach(badge => {
            badge.hidden = !novas;
            badge.textContent = novas > 9 ? "9+" : novas;
        });
        document.querySelectorAll("[data-notificacoes]").forEach(botao =>
            botao.setAttribute("aria-label", novas ? `Notificações (${novas} novas)` : "Notificações"));

        painel.querySelector(".avisos-lista").innerHTML = avisos.length ? avisos.map(a => `
            <a class="aviso${lidas.has(a.id) ? "" : " is-nova"}" href="${F.escapeHtml(a.url)}" data-id="${F.escapeHtml(a.id)}">
                <i class="aviso-nivel is-${a.nivel}" title="${NIVEL[a.nivel]}"></i>
                <span>
                    <strong>${F.escapeHtml(a.titulo)}</strong>
                    <small>${F.escapeHtml(a.texto)}</small>
                </span>
                <time>${quando(a.data)}</time>
            </a>`).join("")
            : '<p class="avisos-vazio">Tudo em dia. Nenhum aviso agora.</p>';
    }

    async function carregarAvisos() {
        if (!servidor) return;
        try {
            avisos = await SmartAPI.request("/api/notificacoes");
            desenharAvisos();
        } catch (erro) {
            // sem servidor: sem avisos
        }
    }

    painel.addEventListener("click", evento => {
        const item = evento.target.closest(".aviso");
        if (item) {
            const lidas = vistas();
            lidas.add(item.dataset.id);
            guardarVistas(lidas);
        }
        if (evento.target.closest("[data-marcar]")) {
            guardarVistas(new Set([...vistas(), ...avisos.map(a => a.id)]));
            desenharAvisos();
        }
    });

    document.addEventListener("click", evento => {
        const sino = evento.target.closest("[data-notificacoes]");
        if (sino) {
            painel.hidden = !painel.hidden;
            if (!painel.hidden) desenharAvisos();
            return;
        }
        if (!painel.hidden && !evento.target.closest(".avisos")) painel.hidden = true;

        if (evento.target.closest("[data-busca]")) abrirBusca();
    });

    document.addEventListener("keydown", evento => {
        if (evento.key === "Escape") painel.hidden = true;
    });

    document.addEventListener("DOMContentLoaded", () => {
        if (!servidor) {
            document.querySelectorAll("[data-notificacoes]").forEach(b => { b.hidden = true; });
        }
        carregarAvisos();
        setInterval(carregarAvisos, 120000);
        if (servidor) {
            SmartAPI.status().then(status => {
                if (!status.demo || document.querySelector(".demo-banner")) return;
                const faixa = document.createElement("div");
                faixa.className = "demo-banner";
                faixa.setAttribute("role", "status");
                faixa.innerHTML = "<strong>Demonstração online.</strong> Pode testar à vontade: os dados voltam ao original todo dia. " +
                    'Código no <a href="https://github.com/Thais-Mainardes/Smart-IA" target="_blank" rel="noopener">GitHub</a>.';
                const conteudo = document.querySelector(".page-content");
                const topo = document.querySelector(".dash-hero");
                if (conteudo) conteudo.prepend(faixa);
                else if (topo) topo.parentNode.insertBefore(faixa, topo);
                else document.body.prepend(faixa);
            }).catch(() => {});
        }
    });

    // =========================================
    // LAYOUT: menu do celular, tabelas em cartões e filtros
    // =========================================

    function alternarMenu(abrir) {
        const aberto = abrir ?? !document.body.classList.contains("menu-aberto");
        document.body.classList.toggle("menu-aberto", aberto);
        document.querySelectorAll(".dash-tabbar [data-menu]").forEach(b => b.setAttribute("aria-expanded", String(aberto)));
    }

    document.addEventListener("click", evento => {
        if (evento.target.closest("[data-menu]")) {
            alternarMenu();
            return;
        }
        if (document.body.classList.contains("menu-aberto") && evento.target.closest(".dash-nav a")) {
            alternarMenu(false);
        }
    });
    document.addEventListener("keydown", evento => {
        if (evento.key === "Escape") alternarMenu(false);
    });

    // No menu "Mais" do celular: conta, tema e sair (no computador ficam no rodapé do menu)
    function montarExtrasDoMenu() {
        const nav = document.querySelector(".dash-sidebar .dash-nav");
        if (!nav || nav.querySelector(".menu-extra")) return;
        const extra = document.createElement("div");
        extra.className = "menu-extra";
        extra.innerHTML = `
            <button type="button" class="btn-secondary" data-theme-toggle-menu>Alternar tema</button>
            <a class="btn-secondary" href="login.html">Sair</a>`;
        extra.querySelector("[data-theme-toggle-menu]").addEventListener("click", () =>
            document.querySelector(".dash-tools [data-theme-toggle]")?.click());
        nav.appendChild(extra);
    }

    // Cada célula ganha o nome da coluna: no celular a linha vira um cartão com rótulos
    function rotularTabela(tabela) {
        const titulos = [...tabela.querySelectorAll("thead th")].map(th => th.textContent.trim());
        if (!titulos.length) return;
        tabela.querySelectorAll("tbody tr").forEach(linha => {
            let coluna = 0;
            [...linha.children].forEach(celula => {
                if (!celula.hasAttribute("colspan") && !celula.hasAttribute("data-label")) {
                    celula.setAttribute("data-label", titulos[coluna] || "");
                }
                coluna += Number(celula.getAttribute("colspan") || 1);
            });
        });
    }

    // Cabeçalho fixo só quando a tabela cabe sem rolagem lateral
    function ajustarCabecalho(tabela) {
        const caixa = tabela.closest(".table-container");
        if (!caixa) return;
        caixa.classList.remove("is-fixavel");
        caixa.classList.toggle("is-fixavel", tabela.scrollWidth <= caixa.clientWidth + 1);
    }

    window.addEventListener("resize", () => document.querySelectorAll("table.data-table").forEach(ajustarCabecalho));

    function observarTabelas() {
        document.querySelectorAll("table.data-table").forEach(tabela => {
            rotularTabela(tabela);
            ajustarCabecalho(tabela);
            if (tabela.dataset.observada) return;
            tabela.dataset.observada = "1";
            new MutationObserver(() => { rotularTabela(tabela); ajustarCabecalho(tabela); })
                .observe(tabela, { childList: true, subtree: true });
        });
    }

    // Filtros: no celular ficam recolhidos atrás de um botão "Filtros"
    function prepararFiltros() {
        document.querySelectorAll(".toolbar").forEach(barra => {
            const extras = barra.querySelectorAll(":scope > label:not(.toolbar-search)");
            if (!extras.length || barra.querySelector(".toolbar-toggle")) return;
            barra.classList.add("is-recolhida");
            const botao = document.createElement("button");
            botao.type = "button";
            botao.className = "btn-secondary toolbar-toggle";
            botao.setAttribute("aria-expanded", "false");
            botao.innerHTML = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M4 6h16"/><path d="M7 12h10"/><path d="M10 18h4"/></svg>Filtros';
            const busca = barra.querySelector(".toolbar-search");
            barra.insertBefore(botao, busca ? busca.nextSibling : barra.firstChild);
            botao.addEventListener("click", () => {
                const recolhida = barra.classList.toggle("is-recolhida");
                botao.setAttribute("aria-expanded", String(!recolhida));
            });
            // Filtro ativo fica visível mesmo recolhido
            const marcar = () => {
                const ativos = [...extras].filter(l => {
                    const campo = l.querySelector("select, input");
                    return campo && campo.value && campo.selectedIndex !== 0;
                }).length;
                botao.classList.toggle("is-active", ativos > 0);
                botao.lastChild.textContent = ativos ? `Filtros (${ativos})` : "Filtros";
            };
            barra.addEventListener("change", marcar);
            marcar();
        });
    }

    // "Limpar filtros" nas telas vazias
    document.addEventListener("click", evento => {
        if (!evento.target.closest("[data-limpar-filtros]")) return;
        const tabela = evento.target.closest("table");
        const secao = tabela?.closest("section, main") || document;
        const barra = secao.querySelector(".toolbar") || document.querySelector(".toolbar");
        if (!barra) return;
        barra.querySelectorAll("input, select").forEach(campo => {
            if (campo.tagName === "SELECT") campo.selectedIndex = 0;
            else campo.value = "";
            campo.dispatchEvent(new Event("input", { bubbles: true }));
            campo.dispatchEvent(new Event("change", { bubbles: true }));
        });
    });

    window.addEventListener("load", () => setTimeout(() => document.body.classList.add("carregou"), 8000));

    function pularParaConteudo() {
        const alvo = document.querySelector(".page-content, .dash-hero");
        if (!alvo || document.querySelector(".skip-link")) return;
        alvo.id = alvo.id || "conteudo";
        alvo.setAttribute("tabindex", "-1");
        const link = document.createElement("a");
        link.className = "skip-link";
        link.href = `#${alvo.id}`;
        link.textContent = "Pular para o conteúdo";
        document.body.prepend(link);
    }

    document.addEventListener("DOMContentLoaded", () => {
        pularParaConteudo();
        montarExtrasDoMenu();
        observarTabelas();
        prepararFiltros();
    });
    window.addEventListener("load", observarTabelas);

    // =========================================
    // TOUR DE PRIMEIRO ACESSO (4 passos, só no dashboard)
    // =========================================

    const PASSOS = [
        { alvo: "#hoje", titulo: "Comece por aqui", texto: "O que pede ação hoje: compras no prazo, dinheiro parado e entregas. Clique em um cartão para ir direto ao assunto." },
        { alvo: ".dash-search", titulo: "Ache qualquer coisa", texto: "Produto, fornecedor, pedido ou tela. No computador, aperte Ctrl + K de qualquer lugar." },
        { alvo: "[data-notificacoes]", titulo: "Avisos importantes", texto: "Falta de estoque, compras e entregas atrasadas e saídas fora do padrão aparecem aqui." },
        { alvo: ".ai-launcher", titulo: "Pergunte ao Smart AI", texto: "\"O que está acabando?\", \"quanto comprar da Nexus?\". Ele responde com os dados do sistema. Atalho: Ctrl + J." }
    ];
    const CHAVE_TOUR = `ssm-tour-visto-${user?.id || "copia"}`;

    function visivel(el) {
        if (!el) return false;
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== "hidden";
    }

    function iniciarTour() {
        const passos = PASSOS.filter(p => visivel(document.querySelector(p.alvo)));
        if (!passos.length) return;
        let atual = 0;

        const realce = document.createElement("div");
        realce.className = "tour-realce";
        const balao = document.createElement("div");
        balao.className = "tour-balao";
        balao.setAttribute("role", "dialog");
        balao.setAttribute("aria-live", "polite");
        document.body.append(realce, balao);

        function terminar() {
            realce.remove();
            balao.remove();
            window.removeEventListener("resize", mostrar);
            try { localStorage.setItem(CHAVE_TOUR, "1"); } catch (erro) { /* sem armazenamento */ }
        }

        function mostrar() {
            const passo = passos[atual];
            const alvo = document.querySelector(passo.alvo);
            alvo.scrollIntoView({ block: "nearest" });
            const r = alvo.getBoundingClientRect();
            const folga = 6;
            Object.assign(realce.style, {
                top: `${r.top - folga}px`, left: `${r.left - folga}px`,
                width: `${r.width + folga * 2}px`, height: `${r.height + folga * 2}px`
            });
            balao.innerHTML = `
                <small>${atual + 1} de ${passos.length}</small>
                <strong>${passo.titulo}</strong>
                <p>${passo.texto}</p>
                <div class="tour-botoes">
                    <button type="button" class="link-button" data-tour-pular ${atual === passos.length - 1 ? "hidden" : ""}>Pular</button><span></span>
                    <button type="button" class="primary-button" data-tour-proximo>${atual === passos.length - 1 ? "Começar a usar" : "Próximo"}</button>
                </div>`;
            // Balão abaixo do alvo; se não couber, acima; sempre dentro da tela
            const largura = Math.min(320, innerWidth - 24);
            balao.style.width = `${largura}px`;
            const altura = balao.offsetHeight;
            let topo = r.bottom + 14;
            if (topo + altura > innerHeight - 12) topo = Math.max(12, r.top - altura - 14);
            let esquerda = Math.min(Math.max(12, r.left), innerWidth - largura - 12);
            Object.assign(balao.style, { top: `${topo}px`, left: `${esquerda}px` });
            balao.querySelector("[data-tour-proximo]").focus();
        }

        balao.addEventListener("click", evento => {
            if (evento.target.closest("[data-tour-pular]")) terminar();
            if (evento.target.closest("[data-tour-proximo]")) {
                atual += 1;
                atual < passos.length ? mostrar() : terminar();
            }
        });
        document.addEventListener("keydown", function sair(evento) {
            if (evento.key === "Escape" && balao.isConnected) {
                terminar();
                document.removeEventListener("keydown", sair);
            }
        });
        window.addEventListener("resize", mostrar);
        mostrar();
    }

    function talvezTour() {
        const pedido = new URLSearchParams(location.search).has("tour");
        let visto = false;
        try { visto = !!localStorage.getItem(CHAVE_TOUR); } catch (erro) { visto = true; }
        // Não aparece em navegador automatizado (testes), a não ser que peçam com ?tour=1
        if (!pedido && (visto || navigator.webdriver || !servidor)) return;
        if (!document.getElementById("hoje")) return;
        // Espera o dashboard e o Smart AI montarem
        setTimeout(iniciarTour, 1400);
    }

    window.addEventListener("load", talvezTour);

    window.SmartBusca = { abrir: abrirBusca, tour: iniciarTour };

})();
