// =========================================
// TEMA CLARO / ESCURO
// Carregado no <head> para aplicar o tema antes da página aparecer.
// =========================================

(function () {

    const STORAGE_KEY = "ssm-theme";
    const root = document.documentElement;

    function getSavedTheme() {
        try {
            return localStorage.getItem(STORAGE_KEY);
        } catch (error) {
            return null;
        }
    }

    function getPreferredTheme() {
        const saved = getSavedTheme();

        if (saved === "light" || saved === "dark") {
            return saved;
        }

        return window.matchMedia &&
            window.matchMedia("(prefers-color-scheme: dark)").matches
            ? "dark"
            : "light";
    }

    const SVG = d => `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
    const ICONE_LUA = SVG('<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>');
    const ICONE_SOL = SVG('<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>');

    function updateToggles(theme) {
        document
            .querySelectorAll("[data-theme-toggle]")
            .forEach(button => {
                const isDark = theme === "dark";
                button.innerHTML = isDark ? ICONE_SOL : ICONE_LUA;
                button.setAttribute(
                    "aria-label",
                    isDark ? "Usar tema claro" : "Usar tema escuro"
                );
                button.title = button.getAttribute("aria-label");
            });
    }

    function applyTheme(theme) {
        root.dataset.theme = theme;
        updateToggles(theme);

        try {
            localStorage.setItem(STORAGE_KEY, theme);
        } catch (error) {
            // Sem armazenamento: o tema vale só nesta visita.
        }

        document.dispatchEvent(
            new CustomEvent("themechange", { detail: { theme } })
        );
    }

    root.dataset.theme = getPreferredTheme();

    document.addEventListener("DOMContentLoaded", () => {
        updateToggles(root.dataset.theme);

        document
            .querySelectorAll("[data-theme-toggle]")
            .forEach(button => {
                button.addEventListener("click", () => {
                    applyTheme(
                        root.dataset.theme === "dark" ? "light" : "dark"
                    );
                });
            });
    });

    // Lê uma cor do design system (ex.: getThemeColor("--chart-primary")).
    window.getThemeColor = function (name) {
        return getComputedStyle(root).getPropertyValue(name).trim();
    };

})();
