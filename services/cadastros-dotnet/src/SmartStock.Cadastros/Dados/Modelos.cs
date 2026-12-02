namespace SmartStock.Cadastros.Dados;

// Linhas do banco. O Dapper liga custo_unitario_brl → CustoUnitarioBrl
// e a API devolve de novo em snake_case, igual ao serviço Python.
// Valores em R$ são double porque o SQLite guarda REAL (as consultas fazem CAST AS REAL
// para o tipo não variar entre linhas).

public class ProdutoView
{
    public string Sku { get; set; } = "";
    public string Produto { get; set; } = "";
    public string Categoria { get; set; } = "";
    public string Unidade { get; set; } = "";
    public string IdFornecedorPadrao { get; set; } = "";
    public string? Localizacao { get; set; }
    public int EstoqueAtual { get; set; }
    public int EstoqueMinimo { get; set; }
    public int EstoqueMaximo { get; set; }
    public string StatusEstoque { get; set; } = "";
    public double CustoUnitarioBrl { get; set; }
    public double PrecoVendaBrl { get; set; }
    public string Fornecedor { get; set; } = "";
    public int LeadTimeDias { get; set; }

    // Calculados (mesma regra de _enriquecer_produto no Python)
    public string Status { get; set; } = "";
    public int SugestaoCompra { get; set; }
    public double ValorEstoqueBrl { get; set; }
}

public class ProdutoDetalhe : ProdutoView
{
    public List<MovimentacaoView> Movimentacoes { get; set; } = [];
}

public class MovimentacaoView
{
    public string IdMovimentacao { get; set; } = "";
    public string DataHora { get; set; } = "";
    public string TipoMovimentacao { get; set; } = "";
    public string Sku { get; set; } = "";
    public int Quantidade { get; set; }
    public string Unidade { get; set; } = "";
    public double ValorUnitarioBrl { get; set; }
    public double ValorTotalBrl { get; set; }
    public string? DocumentoRef { get; set; }
    public string? ParceiroOrigemDestino { get; set; }
    public string? Responsavel { get; set; }
    public string Produto { get; set; } = "";
    public string Categoria { get; set; } = "";
}

public class FornecedorView
{
    public string IdFornecedor { get; set; } = "";
    public string RazaoSocial { get; set; } = "";
    public string Cnpj { get; set; } = "";
    public string? ContatoPrincipal { get; set; }
    public string? Telefone { get; set; }
    public string? Email { get; set; }
    public string? CidadeUf { get; set; }
    public int LeadTimeDias { get; set; }
    public int TotalProdutos { get; set; }
}
