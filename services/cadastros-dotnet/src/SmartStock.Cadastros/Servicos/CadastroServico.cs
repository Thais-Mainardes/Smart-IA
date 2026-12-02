using System.Data;
using System.Data.Common;
using System.Text.RegularExpressions;
using Dapper;
using SmartStock.Cadastros.Dados;
using SmartStock.Cadastros.Dominio;

namespace SmartStock.Cadastros.Servicos;

/// <summary>
/// Produtos, fornecedores e movimentações com as mesmas regras do serviço Python:
/// estoque inicial e edição de estoque viram "Ajuste (Inventário)", saída não deixa o estoque negativo,
/// entrada não passa do máximo e produto com histórico não pode ser excluído.
/// </summary>
public partial class CadastroServico
{
    private const string SqlProdutos = """
        SELECT p.sku, p.produto, p.categoria, p.unidade, p.id_fornecedor_padrao, p.localizacao,
               p.estoque_atual, p.estoque_minimo, p.estoque_maximo, p.status_estoque,
               CAST(p.custo_unitario_brl AS DOUBLE PRECISION) AS custo_unitario_brl,
               CAST(p.preco_venda_brl AS DOUBLE PRECISION) AS preco_venda_brl,
               f.razao_social AS fornecedor, f.lead_time_dias
        FROM produtos p
        JOIN fornecedores f ON f.id_fornecedor = p.id_fornecedor_padrao
        """;

    private const string SqlMovimentacoes = """
        SELECT m.id_movimentacao, CAST(m.data_hora AS TEXT) AS data_hora, m.tipo_movimentacao, m.sku, m.quantidade, m.unidade,
               CAST(m.valor_unitario_brl AS DOUBLE PRECISION) AS valor_unitario_brl, CAST(m.valor_total_brl AS DOUBLE PRECISION) AS valor_total_brl,
               m.documento_ref, m.parceiro_origem_destino,
               m.responsavel, p.produto, p.categoria
        FROM movimentacoes m
        JOIN produtos p ON p.sku = m.sku
        """;

    private readonly Banco _banco;

    public CadastroServico(Banco banco)
    {
        _banco = banco;
    }

    // ---------- Consultas ----------

    public IReadOnlyList<ProdutoView> ListarProdutos()
    {
        using var conexao = _banco.Abrir();
        return conexao.Query<ProdutoView>(SqlProdutos + " ORDER BY p.sku").Select(Enriquecer).ToList();
    }

    public ProdutoDetalhe BuscarProduto(string sku)
    {
        using var conexao = _banco.Abrir();
        var produto = BuscarProduto(conexao, null, sku);
        var detalhe = new ProdutoDetalhe();
        foreach (var propriedade in typeof(ProdutoView).GetProperties())
        {
            propriedade.SetValue(detalhe, propriedade.GetValue(produto));
        }
        detalhe.Movimentacoes = ListarMovimentacoes(conexao, sku, null).ToList();
        return detalhe;
    }

    public IReadOnlyList<MovimentacaoView> ListarMovimentacoes(string? sku, int? limite)
    {
        using var conexao = _banco.Abrir();
        return ListarMovimentacoes(conexao, sku, limite).ToList();
    }

    public IReadOnlyList<FornecedorView> ListarFornecedores()
    {
        using var conexao = _banco.Abrir();
        return conexao.Query<FornecedorView>("""
            SELECT f.id_fornecedor, f.razao_social, f.cnpj, f.contato_principal, f.telefone, f.email,
                   f.cidade_uf, f.lead_time_dias, COUNT(p.sku) AS total_produtos
            FROM fornecedores f
            LEFT JOIN produtos p ON p.id_fornecedor_padrao = f.id_fornecedor
            GROUP BY f.id_fornecedor
            ORDER BY f.id_fornecedor
            """).ToList();
    }

    // ---------- Produtos ----------

    public ProdutoView CriarProduto(Campos campos, Quem quem)
    {
        using var conexao = _banco.Abrir();
        using var transacao = conexao.BeginTransaction();

        var dados = ValidarProduto(conexao, transacao, campos);
        var estoqueInicial = campos.Inteiro("estoque_atual", "o estoque inicial");
        var sku = ProximoId(conexao, transacao, "produtos", "sku", "SKU-", 4);

        conexao.Execute("""
            INSERT INTO produtos (sku, produto, categoria, unidade, id_fornecedor_padrao, localizacao,
                estoque_atual, estoque_minimo, estoque_maximo, status_estoque, custo_unitario_brl, preco_venda_brl)
            VALUES (@Sku, @Produto, @Categoria, @Unidade, @IdFornecedorPadrao, @Localizacao,
                0, @EstoqueMinimo, @EstoqueMaximo, @StatusEstoque, @CustoUnitarioBrl, @PrecoVendaBrl)
            """,
            new
            {
                Sku = sku, dados.Produto, dados.Categoria, dados.Unidade, dados.IdFornecedorPadrao, dados.Localizacao,
                dados.EstoqueMinimo, dados.EstoqueMaximo, StatusEstoque = Regras.StatusEstoque(0, dados.EstoqueMinimo),
                CustoUnitarioBrl = (double)dados.CustoUnitarioBrl, PrecoVendaBrl = (double)dados.PrecoVendaBrl,
            },
            transacao);

        // O estoque inicial entra como ajuste, para o histórico fechar com o saldo.
        if (estoqueInicial != 0)
        {
            var produto = BuscarProduto(conexao, transacao, sku);
            InserirMovimentacao(conexao, transacao, produto, "Ajuste (Inventário)", estoqueInicial,
                "CADASTRO", "Estoque inicial", quem.Nome);
            AtualizarEstoque(conexao, transacao, sku, estoqueInicial, dados.EstoqueMinimo);
        }

        Auditoria.Registrar(conexao, transacao, _banco, quem, "criar", "produto", sku, null, new
        {
            produto = dados.Produto, categoria = dados.Categoria, unidade = dados.Unidade,
            id_fornecedor_padrao = dados.IdFornecedorPadrao, estoque_minimo = dados.EstoqueMinimo,
            estoque_maximo = dados.EstoqueMaximo, custo_unitario_brl = dados.CustoUnitarioBrl,
            preco_venda_brl = dados.PrecoVendaBrl, estoque_atual = estoqueInicial,
        });
        transacao.Commit();
        return BuscarProduto(conexao, null, sku);
    }

    public ProdutoView AtualizarProduto(string sku, Campos campos, Quem quem)
    {
        using var conexao = _banco.Abrir();
        using var transacao = conexao.BeginTransaction();

        var atual = BuscarProduto(conexao, transacao, sku);
        var dados = ValidarProduto(conexao, transacao, campos);

        conexao.Execute("""
            UPDATE produtos SET produto = @Produto, categoria = @Categoria, unidade = @Unidade,
                id_fornecedor_padrao = @IdFornecedorPadrao, localizacao = @Localizacao,
                estoque_minimo = @EstoqueMinimo, estoque_maximo = @EstoqueMaximo,
                custo_unitario_brl = @CustoUnitarioBrl, preco_venda_brl = @PrecoVendaBrl
            WHERE sku = @Sku
            """,
            new
            {
                Sku = sku, dados.Produto, dados.Categoria, dados.Unidade, dados.IdFornecedorPadrao, dados.Localizacao,
                dados.EstoqueMinimo, dados.EstoqueMaximo,
                CustoUnitarioBrl = (double)dados.CustoUnitarioBrl, PrecoVendaBrl = (double)dados.PrecoVendaBrl,
            },
            transacao);

        // Mudar o estoque pela edição gera um ajuste de inventário com a diferença.
        var novoEstoque = atual.EstoqueAtual;
        if (campos.Tem("estoque_atual"))
        {
            novoEstoque = campos.Inteiro("estoque_atual", "o estoque atual");
            var diferenca = novoEstoque - atual.EstoqueAtual;
            if (diferenca != 0)
            {
                var editado = BuscarProduto(conexao, transacao, sku);
                InserirMovimentacao(conexao, transacao, editado, "Ajuste (Inventário)", diferenca,
                    "EDICAO", "Ajuste pela edição do produto", quem.Nome);
            }
        }

        AtualizarEstoque(conexao, transacao, sku, novoEstoque, dados.EstoqueMinimo);

        var (antes, depois) = Auditoria.Diferencas(CamposDoProduto(atual, atual.EstoqueAtual), new Dictionary<string, object?>
        {
            ["produto"] = dados.Produto, ["categoria"] = dados.Categoria, ["unidade"] = dados.Unidade,
            ["id_fornecedor_padrao"] = dados.IdFornecedorPadrao, ["localizacao"] = dados.Localizacao,
            ["estoque_minimo"] = dados.EstoqueMinimo, ["estoque_maximo"] = dados.EstoqueMaximo,
            ["custo_unitario_brl"] = (double)dados.CustoUnitarioBrl, ["preco_venda_brl"] = (double)dados.PrecoVendaBrl,
            ["estoque_atual"] = novoEstoque,
        });
        if (depois.Count > 0)
        {
            Auditoria.Registrar(conexao, transacao, _banco, quem, "editar", "produto", sku, antes, depois);
        }
        transacao.Commit();
        return BuscarProduto(conexao, null, sku);
    }

    public void ExcluirProduto(string sku, Quem quem)
    {
        using var conexao = _banco.Abrir();
        using var transacao = conexao.BeginTransaction();

        var excluido = BuscarProduto(conexao, transacao, sku);
        var movimentos = conexao.ExecuteScalar<long>(
            "SELECT COUNT(*) FROM movimentacoes WHERE sku = @sku", new { sku }, transacao);

        if (movimentos > 0)
        {
            throw new ErroDeNegocio(
                $"Este produto tem {movimentos} movimentação(ões) e não pode ser excluído; o histórico precisa ser mantido.",
                StatusCodes.Status409Conflict);
        }

        conexao.Execute("DELETE FROM produtos WHERE sku = @sku", new { sku }, transacao);
        Auditoria.Registrar(conexao, transacao, _banco, quem, "excluir", "produto", sku,
            new { produto = excluido.Produto, categoria = excluido.Categoria, estoque_atual = excluido.EstoqueAtual });
        transacao.Commit();
    }

    // ---------- Movimentações ----------

    public MovimentacaoView RegistrarMovimentacao(Campos campos, Quem quem)
    {
        using var conexao = _banco.Abrir();
        using var transacao = conexao.BeginTransaction();

        var tipo = campos.Texto("tipo_movimentacao", "o tipo da movimentação", maximo: 35);
        if (!Regras.TiposMovimentacao.TryGetValue(tipo, out var regra))
        {
            throw new ErroDeNegocio($"Tipo inválido. Use um de: {string.Join(", ", Regras.TiposMovimentacao.Keys)}.");
        }

        var produto = BuscarProduto(conexao, transacao, campos.Texto("sku", "o produto", maximo: 15));

        int quantidade;
        try
        {
            quantidade = campos.Inteiro("quantidade", "a quantidade", int.MinValue);
        }
        catch (ErroDeNegocio)
        {
            throw new ErroDeNegocio("Informe a quantidade como número inteiro.");
        }
        if (quantidade == 0)
        {
            throw new ErroDeNegocio("A quantidade não pode ser zero.");
        }

        var comSinal = regra.Sinal == 0 ? quantidade : regra.Sinal * Math.Abs(quantidade);
        var novoEstoque = produto.EstoqueAtual + comSinal;

        if (novoEstoque < 0)
        {
            throw new ErroDeNegocio(
                $"Estoque insuficiente: há {produto.EstoqueAtual} {produto.Unidade} de {produto.Produto}.");
        }
        if (novoEstoque > produto.EstoqueMaximo && comSinal > 0)
        {
            throw new ErroDeNegocio(
                $"A entrada passaria do estoque máximo ({produto.EstoqueMaximo} {produto.Unidade}).");
        }

        var id = InserirMovimentacao(conexao, transacao, produto, tipo, comSinal,
            campos.Texto("documento_ref", "o documento", obrigatorio: false, maximo: 30),
            campos.Texto("parceiro_origem_destino", "o parceiro", obrigatorio: false),
            quem.Nome);
        AtualizarEstoque(conexao, transacao, produto.Sku, novoEstoque, produto.EstoqueMinimo);
        Auditoria.Registrar(conexao, transacao, _banco, quem, "movimentar", "movimentacao", id,
            new { sku = produto.Sku, estoque = produto.EstoqueAtual },
            new { sku = produto.Sku, estoque = novoEstoque, tipo, quantidade = comSinal });

        var registrada = conexao.QuerySingle<MovimentacaoView>(
            SqlMovimentacoes + " WHERE m.id_movimentacao = @id", new { id }, transacao);
        transacao.Commit();
        return registrada;
    }

    // ---------- Fornecedores ----------

    public FornecedorView CriarFornecedor(Campos campos, Quem quem)
    {
        using var conexao = _banco.Abrir();
        using var transacao = conexao.BeginTransaction();

        var cnpj = campos.Texto("cnpj", "o CNPJ", maximo: 20);
        if (!CnpjRegex().IsMatch(cnpj))
        {
            throw new ErroDeNegocio("CNPJ deve estar no formato 00.000.000/0000-00.");
        }
        if (conexao.ExecuteScalar<long>("SELECT COUNT(*) FROM fornecedores WHERE cnpj = @cnpj", new { cnpj }, transacao) > 0)
        {
            throw new ErroDeNegocio("Já existe um fornecedor com este CNPJ.", StatusCodes.Status409Conflict);
        }

        var email = campos.Texto("email", "o e-mail", obrigatorio: false, maximo: 120);
        if (email.Length > 0 && !EmailRegex().IsMatch(email))
        {
            throw new ErroDeNegocio("E-mail inválido.");
        }

        var fornecedor = new FornecedorView
        {
            IdFornecedor = ProximoId(conexao, transacao, "fornecedores", "id_fornecedor", "FOR-", 3),
            RazaoSocial = campos.Texto("razao_social", "a razão social"),
            Cnpj = cnpj,
            ContatoPrincipal = campos.Texto("contato_principal", "o contato", obrigatorio: false, maximo: 100),
            Telefone = campos.Texto("telefone", "o telefone", obrigatorio: false, maximo: 25),
            Email = email,
            CidadeUf = campos.Texto("cidade_uf", "a cidade/UF", obrigatorio: false, maximo: 80),
            LeadTimeDias = campos.Tem("lead_time_dias") ? campos.Inteiro("lead_time_dias", "o prazo de entrega", 1) : 3,
            TotalProdutos = 0,
        };

        conexao.Execute("""
            INSERT INTO fornecedores (id_fornecedor, razao_social, cnpj, contato_principal, telefone, email, cidade_uf, lead_time_dias)
            VALUES (@IdFornecedor, @RazaoSocial, @Cnpj, @ContatoPrincipal, @Telefone, @Email, @CidadeUf, @LeadTimeDias)
            """, fornecedor, transacao);

        Auditoria.Registrar(conexao, transacao, _banco, quem, "criar", "fornecedor", fornecedor.IdFornecedor, null, new
        {
            id_fornecedor = fornecedor.IdFornecedor, razao_social = fornecedor.RazaoSocial, cnpj = fornecedor.Cnpj,
            lead_time_dias = fornecedor.LeadTimeDias,
        });
        transacao.Commit();
        return fornecedor;
    }

    // ---------- Apoio ----------

    private record DadosProduto(
        string Produto, string Categoria, string Unidade, string IdFornecedorPadrao, string Localizacao,
        int EstoqueMinimo, int EstoqueMaximo, decimal CustoUnitarioBrl, decimal PrecoVendaBrl);

    private static DadosProduto ValidarProduto(DbConnection conexao, IDbTransaction transacao, Campos campos)
    {
        var dados = new DadosProduto(
            campos.Texto("produto", "o nome do produto"),
            campos.Texto("categoria", "a categoria", maximo: 60),
            campos.Texto("unidade", "a unidade", maximo: 10).ToUpperInvariant(),
            campos.Texto("id_fornecedor_padrao", "o fornecedor", maximo: 15),
            campos.Texto("localizacao", "a localização", obrigatorio: false, maximo: 50),
            campos.Inteiro("estoque_minimo", "o estoque mínimo"),
            campos.Inteiro("estoque_maximo", "o estoque máximo", 1),
            campos.Dinheiro("custo_unitario_brl", "o custo unitário"),
            campos.Dinheiro("preco_venda_brl", "o preço de venda"));

        if (!Regras.Unidades.Contains(dados.Unidade))
        {
            throw new ErroDeNegocio($"Unidade inválida. Use uma de: {string.Join(", ", Regras.Unidades)}.");
        }
        if (dados.EstoqueMaximo < dados.EstoqueMinimo)
        {
            throw new ErroDeNegocio("O estoque máximo deve ser maior ou igual ao mínimo.");
        }
        var existe = conexao.ExecuteScalar<long>(
            "SELECT COUNT(*) FROM fornecedores WHERE id_fornecedor = @id", new { id = dados.IdFornecedorPadrao }, transacao);
        if (existe == 0)
        {
            throw new ErroDeNegocio("Fornecedor não encontrado.");
        }
        return dados;
    }

    private static Dictionary<string, object?> CamposDoProduto(ProdutoView p, int estoque) => new()
    {
        ["produto"] = p.Produto, ["categoria"] = p.Categoria, ["unidade"] = p.Unidade,
        ["id_fornecedor_padrao"] = p.IdFornecedorPadrao, ["localizacao"] = p.Localizacao ?? "",
        ["estoque_minimo"] = p.EstoqueMinimo, ["estoque_maximo"] = p.EstoqueMaximo,
        ["custo_unitario_brl"] = p.CustoUnitarioBrl, ["preco_venda_brl"] = p.PrecoVendaBrl, ["estoque_atual"] = estoque,
    };

    private static ProdutoView BuscarProduto(DbConnection conexao, IDbTransaction? transacao, string sku)
    {
        var produto = conexao.QuerySingleOrDefault<ProdutoView>(SqlProdutos + " WHERE p.sku = @sku", new { sku }, transacao);
        return produto is null
            ? throw new ErroDeNegocio("Produto não encontrado.", StatusCodes.Status404NotFound)
            : Enriquecer(produto);
    }

    private static IEnumerable<MovimentacaoView> ListarMovimentacoes(DbConnection conexao, string? sku, int? limite)
    {
        var sql = SqlMovimentacoes;
        if (!string.IsNullOrEmpty(sku)) sql += " WHERE m.sku = @sku";
        sql += " ORDER BY m.data_hora DESC, m.id_movimentacao DESC";
        if (limite is > 0) sql += " LIMIT @limite";
        return conexao.Query<MovimentacaoView>(sql, new { sku, limite });
    }

    private static ProdutoView Enriquecer(ProdutoView produto)
    {
        produto.Status = Regras.ChaveStatus(produto.EstoqueAtual, produto.EstoqueMinimo);
        produto.SugestaoCompra = produto.Status == "normal" ? 0 : Math.Max(produto.EstoqueMaximo - produto.EstoqueAtual, 0);
        produto.ValorEstoqueBrl = Math.Round(produto.EstoqueAtual * produto.CustoUnitarioBrl, 2, MidpointRounding.AwayFromZero);
        return produto;
    }

    private static string ProximoId(DbConnection conexao, IDbTransaction transacao, string tabela, string coluna, string prefixo, int digitos)
    {
        // tabela/coluna vêm só do próprio código (nunca do usuário)
        var ultimo = conexao.ExecuteScalar<string?>(
            $"SELECT MAX({coluna}) FROM {tabela} WHERE {coluna} LIKE @padrao", new { padrao = prefixo + "%" }, transacao);
        var numero = ultimo is null ? 1 : int.Parse(ultimo[prefixo.Length..]) + 1;
        return prefixo + numero.ToString(new string('0', digitos));
    }

    private string InserirMovimentacao(DbConnection conexao, IDbTransaction transacao, ProdutoView produto,
        string tipo, int quantidadeComSinal, string? documento, string? parceiro, string? responsavel)
    {
        var preco = Regras.TiposMovimentacao[tipo].PrecoDeCusto ? produto.CustoUnitarioBrl : produto.PrecoVendaBrl;
        var id = ProximoId(conexao, transacao, "movimentacoes", "id_movimentacao", "MOV-", 5);

        conexao.Execute("""
            INSERT INTO movimentacoes (id_movimentacao, data_hora, tipo_movimentacao, sku, quantidade, unidade,
                valor_unitario_brl, valor_total_brl, documento_ref, parceiro_origem_destino, responsavel)
            VALUES (@id, @dataHora, @tipo, @sku, @quantidade, @unidade, @preco, @total, @documento, @parceiro, @responsavel)
            """,
            new
            {
                id,
                dataHora = _banco.Agora(),
                tipo,
                sku = produto.Sku,
                quantidade = quantidadeComSinal,
                unidade = produto.Unidade,
                preco,
                total = Math.Round(Math.Abs(quantidadeComSinal) * preco, 2, MidpointRounding.AwayFromZero),
                documento = string.IsNullOrEmpty(documento) ? null : documento,
                parceiro = string.IsNullOrEmpty(parceiro) ? null : parceiro,
                responsavel = string.IsNullOrEmpty(responsavel) ? null : responsavel,
            },
            transacao);
        return id;
    }

    private static void AtualizarEstoque(DbConnection conexao, IDbTransaction transacao, string sku, int novoEstoque, int minimo)
    {
        conexao.Execute(
            "UPDATE produtos SET estoque_atual = @novoEstoque, status_estoque = @status WHERE sku = @sku",
            new { novoEstoque, status = Regras.StatusEstoque(novoEstoque, minimo), sku },
            transacao);
    }

    [GeneratedRegex(@"^\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}$")]
    private static partial Regex CnpjRegex();

    [GeneratedRegex(@"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
    private static partial Regex EmailRegex();
}
