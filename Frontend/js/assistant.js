// =========================================
// SMART STOCK MANAGER
// SMART AI — chat do assistente
// =========================================
//
// Conversa com a API Python (pasta ai/). Cada resposta pode trazer:
//   - texto em markdown simples (negrito, listas, tabelas)
//   - sugestões de próxima pergunta (botões)
//   - ações: abrir uma tela, baixar um arquivo ou gerar pedido (com confirmação)
// O chat sabe em que tela está: na página de um produto, "ele" é aquele produto.

(function () {

    const API_URL =
        window.SMART_AI_URL ||
        (location.protocol === "file:" || /^55\d\d$/.test(location.port) ? "http://127.0.0.1:5000" : "");

    const CONVERSA_KEY = "smart-ai-conversa";
    const LARGO_KEY = "smart-ai-largo";

    const pagina = (location.pathname.split("/").pop() || "index.html").replace(/\.html$/, "") || "index";
    const skuDaPagina = pagina === "product" ? new URLSearchParams(location.search).get("code") : null;


    // =========================================
    // API
    // =========================================

    async function chamarApi(caminho, opcoes = {}) {
        const token = window.SmartAPI ? SmartAPI.session.token() : "";
        const resposta = await fetch(API_URL + caminho, {
            headers: {
                "Content-Type": "application/json",
                ...(token ? { Authorization: `Bearer ${token}` } : {})
            },
            ...opcoes
        });

        const dados = await resposta.json().catch(() => ({}));

        if (resposta.status === 401 && window.SmartAPI) {
            throw new Error("Sua sessão expirou. Entre de novo para usar o Smart AI.");
        }

        if (!resposta.ok) {
            throw new Error(dados.erro || `Erro ${resposta.status}`);
        }

        return dados;
    }


    // =========================================
    // MARKDOWN SIMPLES
    // =========================================

    function escapar(texto) {
        return String(texto ?? "").replace(/[&<>"']/g, c => ({
            "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;"
        }[c]));
    }

    function inline(texto) {
        return escapar(texto)
            .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
            .replace(/`([^`]+)`/g, "<code>$1</code>")
            .replace(/\b(SKU-\d{4})\b/g, '<a class="ai-sku" href="product.html?code=$1">$1</a>');
    }

    function celulas(linha) {
        return linha.trim().replace(/^\||\|$/g, "").split("|").map(c => c.trim());
    }

    function ehNumero(texto) {
        return /^[▲▼=+\-−]?\s?(R\$\s?)?[\d.,]+\s?(%|×|mi|mil|dias|UN|[A-Z]{2,3})?\s?⚠?$/.test(texto.trim());
    }

    function markdown(texto) {
        const linhas = String(texto ?? "").split("\n");
        const html = [];
        let i = 0;

        while (i < linhas.length) {
            const linha = linhas[i];

            // Tabela: | a | b | seguida de |---|
            if (/^\s*\|/.test(linha) && /^\s*\|?\s*:?-{2,}/.test(linhas[i + 1] || "")) {
                const cabecalho = celulas(linha);
                const corpo = [];
                i += 2;
                while (i < linhas.length && /^\s*\|/.test(linhas[i])) {
                    corpo.push(celulas(linhas[i]));
                    i++;
                }
                const numericas = cabecalho.map((_, c) => corpo.length && corpo.every(l => !l[c] || l[c] === "—" || ehNumero(l[c])));
                html.push(`<div class="ai-table-wrap"><table class="ai-table"><thead><tr>${
                    cabecalho.map((c, n) => `<th${numericas[n] ? ' class="num"' : ""}>${inline(c)}</th>`).join("")
                }</tr></thead><tbody>${
                    corpo.map(l => `<tr>${l.map((c, n) => `<td${numericas[n] ? ' class="num"' : ""}>${inline(c)}</td>`).join("")}</tr>`).join("")
                }</tbody></table></div>`);
                continue;
            }

            // Lista
            if (/^\s*[-•]\s+/.test(linha)) {
                const itens = [];
                while (i < linhas.length && /^\s*[-•]\s+/.test(linhas[i])) {
                    itens.push(`<li>${inline(linhas[i].replace(/^\s*[-•]\s+/, ""))}</li>`);
                    i++;
                }
                html.push(`<ul>${itens.join("")}</ul>`);
                continue;
            }

            // Lista numerada
            if (/^\s*\d+[.)]\s+/.test(linha)) {
                const itens = [];
                while (i < linhas.length && /^\s*\d+[.)]\s+/.test(linhas[i])) {
                    itens.push(`<li>${inline(linhas[i].replace(/^\s*\d+[.)]\s+/, ""))}</li>`);
                    i++;
                }
                html.push(`<ol>${itens.join("")}</ol>`);
                continue;
            }

            if (/^#{1,4}\s+/.test(linha)) {
                html.push(`<p><strong>${inline(linha.replace(/^#{1,4}\s+/, ""))}</strong></p>`);
            } else if (linha.trim()) {
                html.push(`<p>${inline(linha)}</p>`);
            }
            i++;
        }

        return html.join("");
    }


    // =========================================
    // INTERFACE
    // =========================================

    const raiz = document.createElement("div");
    raiz.className = "ai-widget";
    raiz.innerHTML = `
        <button type="button" class="ai-launcher" aria-expanded="false" aria-controls="ai-panel">
            <span class="ai-launcher-icon" aria-hidden="true">✦</span>
            <span>Smart AI</span>
            <i class="ai-badge" hidden></i>
        </button>

        <section class="ai-panel" id="ai-panel" role="dialog" aria-label="Smart AI - assistente do estoque" hidden>

            <header class="ai-header">
                <span class="ai-avatar" aria-hidden="true">✦</span>
                <div class="ai-title">
                    <strong>Smart AI</strong>
                    <small><i class="ai-dot"></i><span class="ai-status">Conectando…</span></small>
                </div>
                <button type="button" class="ai-icon-button" data-ai-wide title="Expandir" aria-label="Expandir painel">⤢</button>
                <button type="button" class="ai-icon-button" data-ai-new title="Nova conversa" aria-label="Nova conversa">＋</button>
                <button type="button" class="ai-icon-button" data-ai-close title="Fechar" aria-label="Fechar">×</button>
            </header>

            <div class="ai-messages" aria-live="polite"></div>

            <form class="ai-form">
                <label class="sr-only" for="ai-input">Mensagem para o Smart AI</label>
                <textarea id="ai-input" rows="1" maxlength="1000" placeholder="Pergunte sobre o estoque…"></textarea>
                <button type="button" class="ai-mic" title="Falar" aria-label="Ditar pergunta" hidden>🎤</button>
                <button type="submit" class="ai-send" aria-label="Enviar">➤</button>
            </form>

        </section>
    `;
    document.body.appendChild(raiz);

    const launcher = raiz.querySelector(".ai-launcher");
    const badge = raiz.querySelector(".ai-badge");
    const painel = raiz.querySelector(".ai-panel");
    const mensagens = raiz.querySelector(".ai-messages");
    const formulario = raiz.querySelector(".ai-form");
    const campo = raiz.querySelector("#ai-input");
    const microfone = raiz.querySelector(".ai-mic");
    const statusTexto = raiz.querySelector(".ai-status");
    const statusPonto = raiz.querySelector(".ai-dot");

    let online = false;
    let enviando = false;

    function rolar() {
        mensagens.scrollTop = mensagens.scrollHeight;
    }

    function limparExtrasAntigos() {
        mensagens.querySelectorAll(".ai-suggestions").forEach(n => n.remove());
    }

    function adicionarUsuario(texto) {
        const bolha = document.createElement("div");
        bolha.className = "ai-message ai-user";
        bolha.textContent = texto;
        mensagens.appendChild(bolha);
        rolar();
    }

    function adicionarBot(dados, extra = "") {
        limparExtrasAntigos();

        const bloco = document.createElement("div");
        bloco.className = `ai-message ai-bot ${extra}`.trim();
        bloco.innerHTML = markdown(dados.texto);

        if (dados.acoes?.length) {
            const acoes = document.createElement("div");
            acoes.className = "ai-actions";
            dados.acoes.forEach(acao => {
                if (acao.tipo === "link") {
                    const link = document.createElement("a");
                    link.className = "ai-action";
                    link.href = acao.url;
                    link.textContent = acao.rotulo;
                    acoes.appendChild(link);
                } else {
                    const botao = document.createElement("button");
                    botao.type = "button";
                    botao.className = "ai-action" + (acao.tipo === "gerar_pedido" ? " is-primary" : "");
                    botao.textContent = acao.rotulo;
                    botao.addEventListener("click", () => executarAcao(acao, botao));
                    acoes.appendChild(botao);
                }
            });
            bloco.appendChild(acoes);
        }

        if (dados.modo === "openai") {
            const selo = document.createElement("small");
            selo.className = "ai-mode";
            selo.textContent = "via OpenAI";
            bloco.appendChild(selo);
        }

        mensagens.appendChild(bloco);

        if (dados.sugestoes?.length) {
            const chips = document.createElement("div");
            chips.className = "ai-suggestions";
            chips.innerHTML = dados.sugestoes
                .map(texto => `<button type="button" class="ai-chip">${escapar(texto)}</button>`)
                .join("");
            mensagens.appendChild(chips);
        }

        rolar();
        return bloco;
    }

    function digitando() {
        const bolha = document.createElement("div");
        bolha.className = "ai-message ai-bot ai-typing";
        bolha.setAttribute("aria-label", "Smart AI está pensando");
        bolha.innerHTML = "<span></span><span></span><span></span>";
        mensagens.appendChild(bolha);
        rolar();
        return bolha;
    }

    function mostrarOffline() {
        adicionarBot({
            texto: "Não consegui falar com o servidor da IA. Abra um terminal na pasta **ai** e rode **python server.py**. Depois clique em ＋ para tentar de novo.",
            sugestoes: []
        }, "ai-error");
    }


    // =========================================
    // AÇÕES DAS RESPOSTAS
    // =========================================

    async function executarAcao(acao, botao) {
        try {
            if (acao.tipo === "baixar") {
                botao.disabled = true;
                await SmartAPI.download(acao.url, acao.nome);
                botao.disabled = false;
                return;
            }

            if (acao.tipo === "gerar_pedido") {
                if (acao.confirmar && !confirm(acao.confirmar)) {
                    return;
                }
                botao.disabled = true;
                const criados = await SmartAPI.generateOrders(acao.fornecedores || undefined);
                botao.textContent = "✓ Pedido gerado";
                const lista = criados.map(p => `- **${p.id_pedido}** · ${p.fornecedor} · ${SmartFormat.money(p.total_brl)}`).join("\n");
                adicionarBot({
                    texto: `${criados.length === 1 ? "Pedido criado" : `${criados.length} pedidos criados`} com status **Aberto**:\n${lista}`,
                    acoes: [{ tipo: "link", rotulo: "Abrir Compras", url: "compras.html" }],
                    sugestoes: ["Pedidos em andamento"]
                });
                document.dispatchEvent(new CustomEvent("smart:dados-alterados"));
            }
        } catch (erro) {
            botao.disabled = false;
            adicionarBot({ texto: erro.message }, "ai-error");
        }
    }


    // =========================================
    // CONVERSA
    // =========================================

    async function verificarStatus() {
        try {
            const dados = await chamarApi("/api/status");
            online = true;
            statusTexto.textContent = dados.modo === "openai" ? "Online · OpenAI" : "Online · modo local";
            statusPonto.className = "ai-dot is-online";
        } catch (erro) {
            online = false;
            statusTexto.textContent = "Servidor offline";
            statusPonto.className = "ai-dot is-offline";
        }
        return online;
    }

    async function boasVindas() {
        mensagens.innerHTML = "";

        if (!online) {
            adicionarBot({ texto: "Olá! Sou o **Smart AI**, o assistente do seu estoque." });
            return;
        }

        try {
            const params = new URLSearchParams({ pagina });
            if (skuDaPagina) {
                params.set("sku", skuDaPagina);
            }
            adicionarBot(await chamarApi(`/api/assistente/boas-vindas?${params}`));
        } catch (erro) {
            adicionarBot({ texto: "Olá! Sou o **Smart AI**. Pergunte sobre o estoque.", sugestoes: ["Ajuda"] });
        }
    }

    async function carregarConversa() {
        const id = sessionStorage.getItem(CONVERSA_KEY);

        if (!id || !online) {
            await boasVindas();
            return;
        }

        try {
            const conversa = await chamarApi(`/api/conversas/${encodeURIComponent(id)}`);
            mensagens.innerHTML = "";

            if (!conversa.mensagens.length) {
                await boasVindas();
                return;
            }

            conversa.mensagens.forEach(registro => {
                adicionarUsuario(registro.mensagem);
                adicionarBot({
                    texto: registro.resposta,
                    sugestoes: registro.sugestoes,
                    acoes: (registro.acoes || []).filter(a => a.tipo !== "gerar_pedido"),
                    modo: registro.modo
                });
            });
        } catch (erro) {
            sessionStorage.removeItem(CONVERSA_KEY);
            await boasVindas();
        }
    }

    async function enviar(texto) {
        texto = texto.trim();

        if (!texto || enviando) {
            return;
        }

        enviando = true;
        limparExtrasAntigos();
        adicionarUsuario(texto);
        campo.value = "";
        ajustarAltura();

        const indicador = digitando();

        try {
            const dados = await chamarApi("/api/chat", {
                method: "POST",
                body: JSON.stringify({
                    mensagem: texto,
                    conversa_id: sessionStorage.getItem(CONVERSA_KEY),
                    pagina,
                    sku: skuDaPagina
                })
            });

            sessionStorage.setItem(CONVERSA_KEY, dados.conversa_id);
            indicador.remove();
            adicionarBot({ texto: dados.resposta, sugestoes: dados.sugestoes, acoes: dados.acoes, modo: dados.modo });

            if (!online) {
                verificarStatus();
            }
        } catch (erro) {
            indicador.remove();

            if (erro instanceof TypeError) {
                online = false;
                verificarStatus();
                mostrarOffline();
            } else {
                adicionarBot({ texto: erro.message }, "ai-error");
            }
        } finally {
            enviando = false;
            campo.focus();
        }
    }

    function ajustarAltura() {
        campo.style.height = "auto";
        campo.style.height = Math.min(campo.scrollHeight, 120) + "px";
    }

    async function abrir() {
        painel.hidden = false;
        badge.hidden = true;
        launcher.setAttribute("aria-expanded", "true");
        raiz.classList.add("is-open");

        if (!mensagens.children.length) {
            await verificarStatus();
            await carregarConversa();

            if (!online) {
                mostrarOffline();
            }
        }

        campo.focus();
    }

    function fechar() {
        painel.hidden = true;
        launcher.setAttribute("aria-expanded", "false");
        raiz.classList.remove("is-open");
        launcher.focus();
    }

    function alternarLargura(largo) {
        raiz.classList.toggle("is-wide", largo);
        localStorage.setItem(LARGO_KEY, largo ? "1" : "");
        const botao = raiz.querySelector("[data-ai-wide]");
        botao.textContent = largo ? "⤡" : "⤢";
        botao.title = largo ? "Reduzir" : "Expandir";
    }

    try {
        alternarLargura(localStorage.getItem(LARGO_KEY) === "1");
    } catch (erro) {
        // Armazenamento indisponível: fica no tamanho padrão
    }


    // =========================================
    // VOZ (quando o navegador suporta)
    // =========================================

    const Reconhecimento = window.SpeechRecognition || window.webkitSpeechRecognition;

    if (Reconhecimento) {
        microfone.hidden = false;
        const reconhecimento = new Reconhecimento();
        reconhecimento.lang = "pt-BR";
        reconhecimento.interimResults = true;

        reconhecimento.addEventListener("result", evento => {
            const texto = Array.from(evento.results).map(r => r[0].transcript).join("");
            campo.value = texto;
            ajustarAltura();
            if (evento.results[evento.results.length - 1].isFinal) {
                enviar(texto);
            }
        });
        reconhecimento.addEventListener("end", () => microfone.classList.remove("is-listening"));
        reconhecimento.addEventListener("error", () => microfone.classList.remove("is-listening"));

        microfone.addEventListener("click", () => {
            if (microfone.classList.contains("is-listening")) {
                reconhecimento.stop();
                return;
            }
            microfone.classList.add("is-listening");
            reconhecimento.start();
        });
    }


    // =========================================
    // ALERTA NO BOTÃO (sem abrir o chat)
    // =========================================

    async function verificarAlertas() {
        if (!window.SmartAPI || !SmartAPI.session.token() || sessionStorage.getItem("smart-ai-alerta-visto")) {
            return;
        }
        try {
            const previsao = await chamarApi("/api/previsao");
            const urgentes = (previsao.resumo.por_situacao.sem_estoque || 0) + (previsao.resumo.por_situacao.comprar_agora || 0);
            if (urgentes && painel.hidden) {
                badge.textContent = urgentes > 99 ? "99+" : urgentes;
                badge.title = `${urgentes} produtos precisam de compra`;
                badge.hidden = false;
                sessionStorage.setItem("smart-ai-alerta-visto", "1");
            }
        } catch (erro) {
            // Sem servidor: sem alerta
        }
    }

    setTimeout(verificarAlertas, 1500);


    // =========================================
    // EVENTOS
    // =========================================

    launcher.addEventListener("click", () => (painel.hidden ? abrir() : fechar()));

    raiz.querySelector("[data-ai-close]").addEventListener("click", fechar);

    raiz.querySelector("[data-ai-wide]").addEventListener("click", () => alternarLargura(!raiz.classList.contains("is-wide")));

    raiz.querySelector("[data-ai-new]").addEventListener("click", async () => {
        sessionStorage.removeItem(CONVERSA_KEY);
        await verificarStatus();
        await boasVindas();
        if (!online) {
            mostrarOffline();
        }
        campo.focus();
    });

    mensagens.addEventListener("click", evento => {
        const chip = evento.target.closest(".ai-chip");
        if (chip) {
            enviar(chip.textContent);
        }
    });

    formulario.addEventListener("submit", evento => {
        evento.preventDefault();
        enviar(campo.value);
    });

    campo.addEventListener("input", ajustarAltura);

    campo.addEventListener("keydown", evento => {
        if (evento.key === "Enter" && !evento.shiftKey) {
            evento.preventDefault();
            enviar(campo.value);
        }
    });

    document.addEventListener("keydown", evento => {
        if (evento.key === "Escape" && !painel.hidden) {
            fechar();
        }
        // Atalho: Ctrl + J (ou ⌘ + J) abre o chat (Ctrl + K é a busca global)
        if ((evento.ctrlKey || evento.metaKey) && evento.key.toLowerCase() === "j") {
            evento.preventDefault();
            painel.hidden ? abrir() : campo.focus();
        }
    });

})();
