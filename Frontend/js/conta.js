// =========================================
// SMART STOCK MANAGER
// CONTA.JS — minha conta, usuários e backups
// =========================================

(async function () {

    const F = window.SmartFormat;
    const el = id => document.getElementById(id);
    const params = new URLSearchParams(location.search);
    let user = SmartSession.user;

    if (!user) {
        el("account-info").innerHTML = "<p>Você está vendo a cópia do banco sem login. Ligue o servidor e entre para gerenciar sua conta.</p>";
        el("password-form").hidden = true;
        document.querySelector(".account-actions").hidden = true;
        return;
    }

    function showError(form, message) {
        const box = form.querySelector(".form-error");
        box.textContent = message;
        box.hidden = !message;
    }

    function guardarSessao(resultado) {
        SmartAPI.session.save(resultado.token, resultado.usuario);
        user = resultado.usuario;
    }


    // ---------- Dados ----------

    function renderInfo() {
        el("account-subtitle").textContent = `Conectado como ${user.nome}.`;
        el("account-info").innerHTML = `
            <div><dt>Nome</dt><dd>${F.escapeHtml(user.nome)}</dd></div>
            <div><dt>E-mail</dt><dd>${F.escapeHtml(user.email)}</dd></div>
            <div><dt>Perfil</dt><dd>${F.escapeHtml(user.perfil_nome || user.perfil)}</dd></div>
            <div><dt>Último acesso</dt><dd>${user.ultimo_login ? F.dateTime(user.ultimo_login) : "—"}</dd></div>
            <div><dt>Pode fazer</dt><dd>${user.perfil === "admin"
                ? "Tudo: cadastros, pedidos, usuários, auditoria, backups, movimentações e relatórios."
                : "Registrar movimentações, receber pedidos e consultar telas e relatórios."}</dd></div>`;
    }

    renderInfo();

    // Primeiro acesso / senha temporária: só a troca de senha fica disponível
    const precisaTrocar = user.deve_trocar_senha || params.get("trocar") === "1";
    if (precisaTrocar) {
        el("must-change").hidden = false;
        document.querySelectorAll(".dash-nav a, [data-admin]").forEach(n => { n.hidden = true; });
        el("current-password").focus();
    }


    // ---------- Trocar senha ----------

    el("password-form").addEventListener("submit", async event => {
        event.preventDefault();
        const form = event.currentTarget;
        showError(form, "");

        if (el("new-password").value !== el("confirm-password").value) {
            showError(form, "As duas senhas novas não são iguais.");
            return;
        }

        try {
            guardarSessao(await SmartAPI.changePassword(el("current-password").value, el("new-password").value));
            form.reset();
            if (precisaTrocar) {
                location.href = "index.html";
                return;
            }
            CrudUI.toast("Senha alterada. Os outros dispositivos precisarão entrar de novo.");
        } catch (error) {
            showError(form, error.message);
        }
    });


    // ---------- Sessões e LGPD ----------

    el("end-sessions").addEventListener("click", async () => {
        if (!confirm("Encerrar a sessão em todos os outros computadores e celulares?")) {
            return;
        }
        try {
            guardarSessao(await SmartAPI.endSessions());
            CrudUI.toast("Pronto: só este dispositivo continua conectado.");
        } catch (error) {
            CrudUI.toast(error.message, "error");
        }
    });

    el("my-data").addEventListener("click", () =>
        SmartAPI.download("/api/me/dados", "meus-dados-smart-stock.json").catch(error => CrudUI.toast(error.message, "error")));

    if (!SmartSession.isAdmin || precisaTrocar) {
        return;
    }


    // ---------- Usuários (administrador) ----------

    const roles = { admin: "Administrador", operador: "Operador" };

    async function renderUsers() {
        const users = await SmartAPI.users();
        el("users").innerHTML = users.map(u => {
            const eu = u.id === user.id;
            const situacao = !u.ativo
                ? '<span class="status status-neutral">Inativo</span>'
                : u.bloqueado_ate
                    ? `<span class="status status-low">Bloqueado até ${F.dateTime(u.bloqueado_ate).slice(-5)}</span>`
                    : u.deve_trocar_senha
                        ? '<span class="status status-warning">Troca de senha pendente</span>'
                        : '<span class="status status-normal">Ativo</span>';
            return `
                <tr>
                    <td><strong>${F.escapeHtml(u.nome)}</strong>${eu ? ' <small class="muted">(você)</small>' : ""}</td>
                    <td class="muted">${F.escapeHtml(u.email)}</td>
                    <td>
                        <select data-role="${u.id}" ${eu || !u.ativo ? "disabled" : ""} aria-label="Perfil de ${F.escapeHtml(u.nome)}">
                            ${Object.entries(roles).map(([v, t]) => `<option value="${v}" ${u.perfil === v ? "selected" : ""}>${t}</option>`).join("")}
                        </select>
                    </td>
                    <td>${situacao}</td>
                    <td class="muted nowrap">${u.ultimo_login ? F.dateTime(u.ultimo_login) : "nunca"}</td>
                    <td>
                        <div class="table-actions">${eu ? "" : `
                            <button type="button" class="btn-sm btn-secondary" data-toggle="${u.id}" data-ativo="${u.ativo ? 1 : 0}">${u.ativo ? "Desativar" : "Reativar"}</button>
                            ${u.ativo ? `<button type="button" class="btn-sm btn-secondary" data-reset="${u.id}">Redefinir senha</button>` : ""}
                            <button type="button" class="btn-sm delete-button" data-anon="${u.id}" title="LGPD: remove nome e e-mail de quem saiu da empresa">Anonimizar</button>`}
                        </div>
                    </td>
                </tr>`;
        }).join("");
    }

    el("users").addEventListener("change", async event => {
        const select = event.target.closest("[data-role]");
        if (!select) {
            return;
        }
        try {
            await SmartAPI.updateUser(select.dataset.role, { perfil: select.value });
            CrudUI.toast("Perfil alterado. A pessoa precisará entrar de novo.");
        } catch (error) {
            CrudUI.toast(error.message, "error");
        }
        renderUsers();
    });

    el("users").addEventListener("click", async event => {
        const botao = event.target.closest("button");
        if (!botao) {
            return;
        }
        try {
            if (botao.dataset.toggle) {
                const ativar = botao.dataset.ativo === "0";
                if (!ativar && !confirm("Desativar este usuário? Ele sai do sistema na hora.")) {
                    return;
                }
                await SmartAPI.updateUser(botao.dataset.toggle, { ativo: ativar });
                CrudUI.toast(ativar ? "Usuário reativado." : "Usuário desativado.");
            }
            if (botao.dataset.reset) {
                if (!confirm("Gerar uma senha temporária? A senha atual deixa de funcionar.")) {
                    return;
                }
                const { senha_temporaria } = await SmartAPI.resetUserPassword(botao.dataset.reset);
                prompt("Senha temporária (aparece só agora). Passe para a pessoa; ela vai trocar no primeiro acesso:", senha_temporaria);
            }
            if (botao.dataset.anon) {
                if (!confirm("Anonimizar? Nome e e-mail serão apagados e a conta desativada. Não dá para desfazer.")) {
                    return;
                }
                await SmartAPI.anonymizeUser(botao.dataset.anon);
                CrudUI.toast("Dados pessoais removidos.");
            }
            renderUsers();
        } catch (error) {
            CrudUI.toast(error.message, "error");
        }
    });

    el("user-form").addEventListener("submit", async event => {
        event.preventDefault();
        const form = event.currentTarget;
        showError(form, "");

        try {
            const created = await SmartAPI.createUser({
                nome: el("user-name").value,
                email: el("user-email").value,
                senha: el("user-password").value,
                perfil: el("user-role").value
            });
            form.reset();
            await renderUsers();
            CrudUI.toast(`${created.nome} pode entrar com ${created.email}.`);
        } catch (error) {
            showError(form, error.message);
        }
    });


    // ---------- Backups ----------

    async function renderBackups(dados) {
        dados = dados || await SmartAPI.backups();
        el("backup-note").textContent =
            `Banco em uso: ${dados.banco}. Um backup é feito automaticamente por dia enquanto o sistema está ligado; os 14 mais recentes ficam guardados.`;
        el("backups").innerHTML = dados.backups.length
            ? dados.backups.map(b => `<tr><td>${F.escapeHtml(b.arquivo)}</td><td class="nowrap">${F.dateTime(b.criado_em)}</td><td class="num">${F.number(b.tamanho_kb)} KB</td></tr>`).join("")
            : F.emptyRow(3, "Nenhum backup ainda", "O primeiro é feito sozinho hoje, ou clique em Fazer backup agora.");
    }

    el("backup-now").addEventListener("click", async event => {
        const botao = event.currentTarget;
        botao.disabled = true;
        try {
            const resultado = await SmartAPI.createBackup();
            await renderBackups();
            CrudUI.toast(`Backup ${resultado.arquivo} criado.`);
        } catch (error) {
            CrudUI.toast(error.message, "error");
        } finally {
            botao.disabled = false;
        }
    });

    renderUsers().catch(error => CrudUI.toast(error.message, "error"));
    renderBackups().catch(() => { el("backup-note").textContent = "Não foi possível listar os backups."; });

})();
