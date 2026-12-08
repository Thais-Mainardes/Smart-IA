// =========================================
// SMART STOCK MANAGER
// CRUD-UI.JS — modais, mensagens e paginação
// =========================================

(function () {

    // ---------- Modal ----------

    function setupModal(modalId) {
        const modal = document.getElementById(modalId);
        const form = modal.querySelector("form");
        const errorBox = modal.querySelector(".form-error");
        let opener = null;

        function open(trigger) {
            opener = trigger || document.activeElement;
            errorBox.hidden = true;
            modal.hidden = false;
            const first = form.querySelector("input:not([type=hidden]), select");
            if (first) {
                first.focus();
            }
        }

        function close() {
            modal.hidden = true;
            form.reset();
            form.querySelectorAll("[aria-invalid]").forEach(el => el.removeAttribute("aria-invalid"));
            if (opener && opener.focus) {
                opener.focus();
            }
        }

        function showError(message, fieldId) {
            errorBox.textContent = message;
            errorBox.hidden = false;
            if (fieldId) {
                const field = document.getElementById(fieldId);
                if (field) {
                    field.setAttribute("aria-invalid", "true");
                    field.focus();
                }
            }
        }

        modal.querySelectorAll("[data-close]").forEach(button => button.addEventListener("click", close));

        modal.addEventListener("click", event => {
            if (event.target === modal) {
                close();
            }
        });

        document.addEventListener("keydown", event => {
            if (event.key === "Escape" && !modal.hidden) {
                close();
            }
        });

        return { modal, form, open, close, showError, setTitle: text => {
            modal.querySelector(".modal-header h2").textContent = text;
        } };
    }


    // ---------- Aviso rápido ----------

    function toast(message, kind = "success") {
        let box = document.querySelector(".toast");

        if (!box) {
            box = document.createElement("div");
            box.className = "toast";
            box.setAttribute("role", "status");
            document.body.appendChild(box);
        }

        box.textContent = message;
        box.dataset.kind = kind;
        box.classList.add("is-visible");
        clearTimeout(box._timer);
        box._timer = setTimeout(() => box.classList.remove("is-visible"), 3200);
    }


    // ---------- Paginação ----------

    function paginate(list, page, size) {
        const pages = Math.max(1, Math.ceil(list.length / size));
        const current = Math.min(Math.max(1, page), pages);
        return {
            items: list.slice((current - 1) * size, current * size),
            page: current,
            pages
        };
    }

    function renderPager(container, page, pages, onChange) {
        if (pages <= 1) {
            container.innerHTML = "";
            return;
        }

        container.innerHTML = `
            <button type="button" class="pager-button" data-page="${page - 1}" ${page === 1 ? "disabled" : ""} aria-label="Página anterior">‹</button>
            <span>Página <strong>${page}</strong> de ${pages}</span>
            <button type="button" class="pager-button" data-page="${page + 1}" ${page === pages ? "disabled" : ""} aria-label="Próxima página">›</button>
        `;

        container.querySelectorAll("button[data-page]").forEach(button => {
            button.addEventListener("click", () => onChange(Number(button.dataset.page)));
        });
    }


    // ---------- Normalização para busca ----------

    function normalize(text) {
        return String(text || "")
            .normalize("NFD")
            .replace(/[̀-ͯ]/g, "")
            .toLowerCase();
    }

    // ---------- Ordenar por coluna ----------
    // colunas: { índice da coluna: função que devolve o valor de comparação }
    // Clicar no cabeçalho alterna crescente/decrescente; a escolha fica salva por tela.

    function sortable(table, colunas, onChange, chave) {
        const memoria = `ssm-ordem-${chave || location.pathname}`;
        let estado = null;
        try { estado = JSON.parse(localStorage.getItem(memoria) || "null"); } catch (erro) { estado = null; }

        const titulos = [...table.querySelectorAll("thead th")];

        function marcar() {
            titulos.forEach((th, i) => {
                if (!(i in colunas)) return;
                const ativo = estado && estado.col === i;
                th.setAttribute("aria-sort", ativo ? (estado.dir > 0 ? "ascending" : "descending") : "none");
            });
        }

        titulos.forEach((th, i) => {
            if (!(i in colunas)) return;
            th.classList.add("is-sortable");
            const botao = document.createElement("button");
            botao.type = "button";
            botao.className = "th-sort";
            botao.innerHTML = `<span>${th.innerHTML}</span><i aria-hidden="true"></i>`;
            th.innerHTML = "";
            th.appendChild(botao);
            botao.addEventListener("click", () => {
                estado = estado && estado.col === i
                    ? (estado.dir > 0 ? { col: i, dir: -1 } : null)   // 3º clique volta à ordem original
                    : { col: i, dir: 1 };
                try { localStorage.setItem(memoria, JSON.stringify(estado)); } catch (erro) { /* sem armazenamento */ }
                marcar();
                onChange();
            });
        });
        marcar();

        const comparar = new Intl.Collator("pt-BR", { numeric: true, sensitivity: "base" }).compare;
        return {
            apply(lista) {
                if (!estado || !(estado.col in colunas)) return lista;
                const valor = colunas[estado.col];
                return [...lista].sort((a, b) => {
                    const x = valor(a), y = valor(b);
                    const r = typeof x === "number" && typeof y === "number" ? x - y : comparar(String(x ?? ""), String(y ?? ""));
                    return r * estado.dir;
                });
            }
        };
    }

    window.CrudUI = { setupModal, toast, paginate, renderPager, normalize, sortable };

})();
