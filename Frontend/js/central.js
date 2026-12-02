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
                return `<a class="cmdk-item${i === selecionado ? " is-selected" : ""}" href="${F.escapeHtml(item.url)}" role="option" data-i="${i}">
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
        consultar();
        setTimeout(() => campo.focus(), 0);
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

    window.SmartBusca = { abrir: abrirBusca };

})();
