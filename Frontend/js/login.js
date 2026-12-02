// =========================================
// SMART STOCK MANAGER
// LOGIN.JS — entrar, esqueci a senha e nova senha pelo link do e-mail
// =========================================

(function () {

    const form = document.getElementById("login-form");
    const forgotForm = document.getElementById("forgot-form");
    const resetForm = document.getElementById("reset-form");
    const message = document.getElementById("login-message");
    const copyButton = document.getElementById("use-copy");
    const hint = document.getElementById("login-hint");
    const title = document.querySelector(".login-card h1");
    const params = new URLSearchParams(location.search);

    // Só volta para páginas do próprio sistema.
    const next = /^[a-z-]+\.html(\?[\w=&%.-]*)?$/i.test(params.get("next") || "")
        ? params.get("next")
        : "index.html";

    function show(text, kind) {
        message.textContent = text;
        message.className = kind ? `is-${kind}` : "";
    }

    function mostrar(qual, titulo) {
        [form, forgotForm, resetForm].forEach(f => { f.hidden = f !== qual; });
        hint.hidden = qual !== form;
        title.textContent = titulo;
        show("");
        qual.querySelector("input")?.focus();
    }

    function entrar(result) {
        SmartAPI.session.save(result.token, result.usuario);
        location.href = result.usuario.deve_trocar_senha ? "conta.html?trocar=1" : next;
    }

    if (params.get("msg")) {
        show(params.get("msg"), "error");
    }


    // ---------- Entrar ----------

    form.addEventListener("submit", async event => {
        event.preventDefault();

        const button = form.querySelector("button[type=submit]");
        button.disabled = true;
        show("Entrando…");

        try {
            const result = await SmartAPI.login(
                document.getElementById("email").value,
                document.getElementById("password").value
            );
            show(`Bem-vindo(a), ${result.usuario.nome}!`, "success");
            entrar(result);
        } catch (error) {
            show(error.message, "error");

            if (error.offline) {
                copyButton.hidden = false;
            }
        } finally {
            button.disabled = false;
        }
    });


    // ---------- Esqueci minha senha ----------

    document.getElementById("show-forgot").addEventListener("click", () => {
        document.getElementById("forgot-email").value = document.getElementById("email").value;
        mostrar(forgotForm, "Esqueci minha senha");
    });

    forgotForm.querySelector("[data-back]").addEventListener("click", () => mostrar(form, "Entrar no sistema"));

    forgotForm.addEventListener("submit", async event => {
        event.preventDefault();
        const button = forgotForm.querySelector("button[type=submit]");
        button.disabled = true;
        try {
            const result = await SmartAPI.forgotPassword(document.getElementById("forgot-email").value);
            show(result.mensagem, "success");
        } catch (error) {
            show(error.message, "error");
        } finally {
            button.disabled = false;
        }
    });


    // ---------- Nova senha pelo link do e-mail ----------

    const resetToken = params.get("redefinir");
    if (resetToken) {
        history.replaceState(null, "", "login.html");
        mostrar(resetForm, "Nova senha");
    }

    resetForm.addEventListener("submit", async event => {
        event.preventDefault();
        const nova = document.getElementById("reset-password").value;
        if (nova !== document.getElementById("reset-confirm").value) {
            show("As duas senhas não são iguais.", "error");
            return;
        }
        const button = resetForm.querySelector("button[type=submit]");
        button.disabled = true;
        try {
            entrar(await SmartAPI.resetPassword(resetToken, nova));
        } catch (error) {
            show(error.message, "error");
        } finally {
            button.disabled = false;
        }
    });


    // ---------- Cópia do banco (servidor desligado) ----------

    copyButton.addEventListener("click", () => {
        SmartAPI.session.clear();
        SmartAPI.session.useCopy();
        location.href = next;
    });

    SmartAPI.status().then(status => {
        if (!status.demo) return;
        // Demonstração online: um clique preenche o acesso
        const hint = document.getElementById("login-hint");
        hint.classList.add("is-demo");
        hint.innerHTML = `<p><strong>Demonstração online.</strong> Os dados voltam ao original todo dia. Entre com:</p>` +
            status.demonstracao.contas.map(c => `
                <button type="button" class="demo-account" data-email="${c.email}" data-senha="${c.senha}">
                    <strong>${c.perfil}</strong><span>${c.email} · ${c.senha}</span>
                </button>`).join("");
        hint.addEventListener("click", event => {
            const conta = event.target.closest(".demo-account");
            if (!conta) return;
            document.getElementById("email").value = conta.dataset.email;
            document.getElementById("password").value = conta.dataset.senha;
            document.querySelector("#login-form button[type=submit]").click();
        });
    }).catch(() => {
        show("Servidor desligado. Dê dois cliques em INICIAR.bat para ligar.", "error");
        copyButton.hidden = false;
    });

})();
