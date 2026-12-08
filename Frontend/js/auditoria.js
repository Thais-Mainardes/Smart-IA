// =========================================
// SMART STOCK MANAGER
// AUDITORIA.JS — quem alterou o quê, quando e de onde
// =========================================

(async function () {

    const F = window.SmartFormat;
    const el = id => document.getElementById(id);
    const POR_PAGINA = 50;

    const ACOES = {
        criar: ["Criou", "status-normal"],
        editar: ["Editou", "status-info"],
        excluir: ["Excluiu", "status-low"],
        movimentar: ["Movimentou", "status-info"],
        enviar: ["Enviou", "status-info"],
        receber: ["Recebeu", "status-normal"],
        cancelar: ["Cancelou", "status-low"],
        login: ["Entrou", "status-neutral"],
        logout: ["Saiu", "status-neutral"],
        login_falhou: ["Login recusado", "status-warning"],
        bloqueio: ["Bloqueio", "status-low"],
        trocar_senha: ["Trocou a senha", "status-neutral"],
        redefinir_senha: ["Senha temporária", "status-warning"],
        redefinir_senha_email: ["Nova senha (e-mail)", "status-neutral"],
        pedir_redefinicao: ["Pediu nova senha", "status-neutral"],
        encerrar_sessoes: ["Encerrou sessões", "status-neutral"],
        anonimizar: ["Anonimizou", "status-low"],
        backup: ["Backup", "status-neutral"]
    };

    const ENTIDADES = {
        produto: "Produto", movimentacao: "Movimentação", fornecedor: "Fornecedor", pedido: "Pedido",
        usuario: "Usuário", acesso: "Acesso", sistema: "Sistema"
    };

    const ROTULOS = {
        estoque_atual: "estoque", estoque: "estoque", custo_unitario_brl: "custo", preco_venda_brl: "preço",
        estoque_minimo: "mínimo", estoque_maximo: "máximo", id_fornecedor_padrao: "fornecedor",
        localizacao: "local", status: "status", perfil: "perfil", ativo: "ativo", quantidade: "quantidade",
        tipo: "tipo", total_brl: "total", razao_social: "razão social", tentativas: "tentativas", motivo: "motivo"
    };

    let pagina = 1;
    let filtrosCarregados = false;

    const filtros = () => {
        const valores = {
            entidade: el("f-entidade").value, acao: el("f-acao").value, usuario: el("f-usuario").value.trim(),
            chave: el("f-chave").value.trim(), inicio: el("f-inicio").value, fim: el("f-fim").value
        };
        return Object.fromEntries(Object.entries(valores).filter(([, v]) => v));
    };

    function valor(v) {
        if (v === null || v === undefined || v === "") return "—";
        if (typeof v === "object") return Object.entries(v).map(([k, x]) => `${k}: ${x}`).join(", ");
        return String(v);
    }

    function mudancas(item) {
        const antes = item.antes || {};
        const depois = item.depois || {};
        const campos = [...new Set([...Object.keys(antes), ...Object.keys(depois)])];
        if (!campos.length) return '<span class="muted">—</span>';
        return campos.slice(0, 6).map(campo => {
            const nome = ROTULOS[campo] || campo.replaceAll("_", " ");
            if (campo in antes && campo in depois) {
                return `<span class="audit-change"><b>${F.escapeHtml(nome)}</b> ${F.escapeHtml(valor(antes[campo]))} → <strong>${F.escapeHtml(valor(depois[campo]))}</strong></span>`;
            }
            const v = campo in depois ? depois[campo] : antes[campo];
            return `<span class="audit-change"><b>${F.escapeHtml(nome)}</b> ${F.escapeHtml(valor(v))}</span>`;
        }).join("") + (campos.length > 6 ? `<span class="muted">+${campos.length - 6} campos</span>` : "");
    }

    function linkDaChave(item) {
        const chave = F.escapeHtml(item.chave || "—");
        if (item.entidade === "produto" && item.chave) return `<a class="product-link" href="product.html?code=${encodeURIComponent(item.chave)}">${chave}</a>`;
        return chave;
    }

    async function carregar() {
        let dados;
        try {
            dados = await SmartAPI.audit({ ...filtros(), pagina, por_pagina: POR_PAGINA });
        } catch (error) {
            el("audit").innerHTML = `<tr class="empty-row"><td colspan="7">${F.escapeHtml(error.message)}</td></tr>`;
            return;
        }

        if (!filtrosCarregados) {
            el("f-entidade").innerHTML += dados.entidades.map(e => `<option value="${e}">${ENTIDADES[e] || e}</option>`).join("");
            el("f-acao").innerHTML += dados.acoes.map(a => `<option value="${a}">${(ACOES[a] || [a])[0]}</option>`).join("");
            filtrosCarregados = true;
        }

        el("audit-count").textContent = `${F.number(dados.total)} eventos`;
        el("audit").innerHTML = dados.itens.length ? dados.itens.map(item => {
            const [rotulo, classe] = ACOES[item.acao] || [item.acao, "status-neutral"];
            return `
                <tr>
                    <td class="nowrap">${F.dateTime(item.data_hora)}</td>
                    <td>${F.escapeHtml(item.usuario || "—")}</td>
                    <td><span class="status ${classe}">${F.escapeHtml(rotulo)}</span></td>
                    <td>${F.escapeHtml(ENTIDADES[item.entidade] || item.entidade)}</td>
                    <td class="nowrap">${linkDaChave(item)}</td>
                    <td class="audit-changes">${mudancas(item)}</td>
                    <td class="muted nowrap"><small>${F.escapeHtml(item.ip || "—")}<br>${F.escapeHtml(item.servico)}</small></td>
                </tr>`;
        }).join("") : F.emptyRow(7, "Nenhum evento com esses filtros", "Tente outro período ou outra ação.", F.LIMPAR);

        CrudUI.renderPager(el("audit-pager"), pagina, Math.max(1, Math.ceil(dados.total / POR_PAGINA)), proxima => {
            pagina = proxima;
            carregar();
        });
    }

    let espera;
    ["f-entidade", "f-acao", "f-inicio", "f-fim", "f-usuario", "f-chave"].forEach(id => el(id).addEventListener("input", () => {
        clearTimeout(espera);
        espera = setTimeout(() => { pagina = 1; carregar(); }, 250);
    }));

    el("export-csv").addEventListener("click", () =>
        SmartAPI.download(`/api/auditoria/exportar.csv?${new URLSearchParams(filtros())}`, "auditoria.csv")
            .catch(error => CrudUI.toast(error.message, "error")));

    if (!SmartSession.isAdmin) {
        document.querySelector(".page-content").innerHTML =
            '<p class="offline-banner"><strong>Somente administradores</strong> podem ver a auditoria.</p>';
        return;
    }

    carregar();

})();
