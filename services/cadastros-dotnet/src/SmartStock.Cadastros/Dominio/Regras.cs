namespace SmartStock.Cadastros.Dominio;

/// <summary>Regras do estoque — as mesmas do serviço Python e das views do banco.</summary>
public static class Regras
{
    public const double LimiteCritico = 0.35;

    public static readonly string[] Unidades = ["UN", "CX", "PCT", "FD", "RL", "JG", "PAR", "GL", "KG", "L", "M"];

    /// <summary>Tipo da movimentação → sinal da quantidade (0 = vem da própria quantidade) e preço usado.</summary>
    public static readonly IReadOnlyDictionary<string, (int Sinal, bool PrecoDeCusto)> TiposMovimentacao =
        new Dictionary<string, (int, bool)>
        {
            ["Entrada (Compra)"] = (1, true),
            ["Devolução Cliente"] = (1, false),
            ["Saída (Venda)"] = (-1, false),
            ["Saída (Uso Interno)"] = (-1, true),
            ["Ajuste (Inventário)"] = (0, true),
        };

    /// <summary>Texto gravado em produtos.status_estoque (verde, âmbar, vermelho).</summary>
    public static string StatusEstoque(int atual, int minimo)
    {
        if (atual <= 0) return "Vermelho (Sem Estoque)";
        if (atual <= minimo * LimiteCritico) return "Vermelho (Crítico)";
        if (atual <= minimo) return "Âmbar (Estoque Baixo)";
        return "Verde (Normal)";
    }

    /// <summary>Chave usada pelas telas: low (crítico), warning (estoque baixo) ou normal.</summary>
    public static string ChaveStatus(int atual, int minimo)
    {
        if (atual <= minimo * LimiteCritico) return "low";
        if (atual <= minimo) return "warning";
        return "normal";
    }
}
