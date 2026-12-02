// =========================================
// SMART STOCK MANAGER
// SESSION.JS — usuário logado em todas as telas
// =========================================
//
// Carregado logo depois de api.js. Sem login, manda para a tela de
// entrada (a não ser que a pessoa tenha escolhido ver a cópia do banco).
// Mostra o nome e o perfil na barra superior e esconde o que é só do
// administrador ([data-admin]).

(function () {

    const { session } = SmartAPI;
    const user = session.user();

    if (!user && !session.isCopy()) {
        SmartAPI.goToLogin();
        return;
    }

    // Primeiro acesso ou senha temporária: troca a senha antes de usar o sistema
    if (user?.deve_trocar_senha && !/conta\.html$/.test(location.pathname)) {
        location.replace("conta.html?trocar=1");
        return;
    }

    const isAdmin = user?.perfil === "admin";
    document.documentElement.dataset.perfil = user ? user.perfil : "copia";

    document.addEventListener("DOMContentLoaded", () => {
        const tools = document.querySelector(".dash-tools");
        const logout = tools?.querySelector('a[href="login.html"]');

        if (tools) {
            const chip = document.createElement("a");
            chip.href = "conta.html";
            chip.className = "user-chip";
            chip.title = "Minha conta";
            chip.innerHTML = user
                ? `<span class="user-chip-avatar" aria-hidden="true">${SmartFormat.escapeHtml(user.nome.charAt(0))}</span>
                   <span class="user-chip-text"><strong>${SmartFormat.escapeHtml(user.nome)}</strong><small>${SmartFormat.escapeHtml(user.perfil_nome || user.perfil)}</small></span>`
                : `<span class="user-chip-text"><strong>Cópia do banco</strong><small>somente leitura</small></span>`;
            tools.prepend(chip);
        }

        if (logout) {
            logout.addEventListener("click", event => {
                event.preventDefault();
                // Registra a saída na auditoria e limpa a sessão, mesmo se o servidor não responder
                SmartAPI.logout().catch(() => null).finally(() => {
                    session.clear();
                    location.href = "login.html";
                });
            });
        }

        if (!isAdmin) {
            document.querySelectorAll("[data-admin]").forEach(element => {
                element.hidden = true;
            });
        }
    });

    window.SmartSession = { user, isAdmin };

})();
