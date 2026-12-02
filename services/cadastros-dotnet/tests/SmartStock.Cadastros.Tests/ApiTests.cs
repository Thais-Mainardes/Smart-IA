using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Data.Sqlite;
using Xunit;

namespace SmartStock.Cadastros.Tests;

/// <summary>Sobe a API com um banco novo, criado a partir do script SQL do projeto (150 produtos).</summary>
public sealed class Api : IDisposable
{
    // Tokens gerados pelo serviço Python (PyJWT, HS256) com a chave de teste — prova que os serviços se entendem.
    public const string Chave = "chave-de-teste-com-mais-de-32-caracteres";
    public const string TokenAdmin = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzbWFydC1zdG9jayIsImlhdCI6MTc2NDUwNDAwMCwiZXhwIjo0MTAyNDQ0ODAwLCJzdWIiOiIxIiwibm9tZSI6IkFkbWluaXN0cmFkb3IiLCJlbWFpbCI6ImFkbWluQHNtYXJ0c3RvY2suY29tIiwicGVyZmlsIjoiYWRtaW4ifQ.EzzPm9kD2IeiqsTu11SOceGlzDWZkZJEoSDZ8OtQgTk";
    public const string TokenOperador = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzbWFydC1zdG9jayIsImlhdCI6MTc2NDUwNDAwMCwiZXhwIjo0MTAyNDQ0ODAwLCJzdWIiOiIyIiwibm9tZSI6Ik9wZXJhZG9yIGRlIEVzdG9xdWUiLCJlbWFpbCI6Im9wZXJhZG9yQHNtYXJ0c3RvY2suY29tIiwicGVyZmlsIjoib3BlcmFkb3IifQ.fFKn85hW9tFe53sP4xJv_oYAiSxNceLXsCAOPAg0KaM";

    private readonly string _banco = Path.Combine(Path.GetTempPath(), $"cadastros-{Guid.NewGuid():N}.db");
    private readonly WebApplicationFactory<Program> _fabrica;

    public Api()
    {
        // Mesmo resultado das migrations 001 e 003 do serviço Python (estrutura + auditoria)
        var script = File.ReadAllText(ScriptDoProjeto()).Replace("GREATEST(", "MAX(") + """

            CREATE TABLE auditoria (
                id_auditoria INTEGER PRIMARY KEY AUTOINCREMENT, data_hora TIMESTAMP NOT NULL, id_usuario INTEGER,
                usuario VARCHAR(100), acao VARCHAR(40) NOT NULL, entidade VARCHAR(40) NOT NULL, chave VARCHAR(60),
                antes TEXT, depois TEXT, ip VARCHAR(64), servico VARCHAR(20) NOT NULL DEFAULT 'python');
            """;
        using (var conexao = new SqliteConnection($"Data Source={_banco}"))
        {
            conexao.Open();
            using var comando = conexao.CreateCommand();
            comando.CommandText = script;
            comando.ExecuteNonQuery();
        }

        _fabrica = new WebApplicationFactory<Program>().WithWebHostBuilder(host =>
        {
            host.UseSetting("DB_PATH", _banco);
            host.UseSetting("SECRET_KEY", Chave);
        });
    }

    public long Contar(string sql)
    {
        using var conexao = new SqliteConnection($"Data Source={_banco}");
        conexao.Open();
        using var comando = conexao.CreateCommand();
        comando.CommandText = sql;
        return (long)comando.ExecuteScalar()!;
    }

    public HttpClient Cliente(string? token = TokenAdmin)
    {
        var cliente = _fabrica.CreateClient();
        if (token is not null)
        {
            cliente.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);
        }
        return cliente;
    }

    private static string ScriptDoProjeto()
    {
        for (var pasta = new DirectoryInfo(AppContext.BaseDirectory); pasta is not null; pasta = pasta.Parent)
        {
            var script = Path.Combine(pasta.FullName, "ai", "data", "smart_stock_manager_1000.sql");
            if (File.Exists(script)) return script;
        }
        throw new FileNotFoundException("ai/data/smart_stock_manager_1000.sql não encontrado");
    }

    public void Dispose()
    {
        _fabrica.Dispose();
        SqliteConnection.ClearAllPools();
        File.Delete(_banco);
    }
}

public class ApiTests
{
    private static async Task<JsonElement> Json(HttpResponseMessage resposta) =>
        JsonDocument.Parse(await resposta.Content.ReadAsStringAsync()).RootElement;

    [Fact]
    public async Task SemTokenRecebe401NoFormatoDoSistema()
    {
        using var api = new Api();
        var resposta = await api.Cliente(token: null).GetAsync("/api/produtos");

        Assert.Equal(HttpStatusCode.Unauthorized, resposta.StatusCode);
        Assert.Equal("Entre no sistema para continuar.", (await Json(resposta)).GetProperty("erro").GetString());
    }

    [Fact]
    public async Task TokenAdulteradoRecebe401()
    {
        using var api = new Api();
        var resposta = await api.Cliente(Api.TokenAdmin[..^2] + "xx").GetAsync("/api/produtos");
        Assert.Equal(HttpStatusCode.Unauthorized, resposta.StatusCode);
    }

    [Fact]
    public async Task ListaProdutosComOMesmoJsonDoPython()
    {
        using var api = new Api();
        var produtos = await Json(await api.Cliente().GetAsync("/api/produtos"));

        Assert.Equal(150, produtos.GetArrayLength());
        var primeiro = produtos[0];
        Assert.Equal("SKU-1001", primeiro.GetProperty("sku").GetString());
        Assert.Equal("FOR-004", primeiro.GetProperty("id_fornecedor_padrao").GetString());
        Assert.Equal("normal", primeiro.GetProperty("status").GetString());
        Assert.Equal(54400m, primeiro.GetProperty("valor_estoque_brl").GetDecimal());
        Assert.Equal(6, primeiro.GetProperty("lead_time_dias").GetInt32());
    }

    [Fact]
    public async Task DetalheDoProdutoTrazOHistorico()
    {
        using var api = new Api();
        var produto = await Json(await api.Cliente().GetAsync("/api/produtos/SKU-1010"));

        Assert.Equal("Mouse Óptico Ergonômico", produto.GetProperty("produto").GetString());
        Assert.True(produto.GetProperty("movimentacoes").GetArrayLength() > 0);

        var inexistente = await api.Cliente().GetAsync("/api/produtos/SKU-9999");
        Assert.Equal(HttpStatusCode.NotFound, inexistente.StatusCode);
    }

    [Fact]
    public async Task OperadorNaoCadastraProduto()
    {
        using var api = new Api();
        var resposta = await api.Cliente(Api.TokenOperador).PostAsJsonAsync("/api/produtos", new { produto = "X" });

        Assert.Equal(HttpStatusCode.Forbidden, resposta.StatusCode);
        Assert.Equal("Seu perfil não tem permissão para esta ação.", (await Json(resposta)).GetProperty("erro").GetString());
    }

    [Fact]
    public async Task CadastroComEstoqueInicialGeraAjusteNoHistorico()
    {
        using var api = new Api();
        var resposta = await api.Cliente().PostAsJsonAsync("/api/produtos", new
        {
            produto = "Headset USB",
            categoria = "Eletrônicos & TI",
            unidade = "un",
            id_fornecedor_padrao = "FOR-001",
            localizacao = "A-10",
            estoque_minimo = "10",
            estoque_maximo = 50,
            custo_unitario_brl = "89,90",
            preco_venda_brl = 129.9,
            estoque_atual = 20,
        });

        Assert.Equal(HttpStatusCode.Created, resposta.StatusCode);
        var criado = await Json(resposta);
        Assert.Equal("SKU-1151", criado.GetProperty("sku").GetString());
        Assert.Equal("UN", criado.GetProperty("unidade").GetString());
        Assert.Equal(20, criado.GetProperty("estoque_atual").GetInt32());

        var historico = await Json(await api.Cliente().GetAsync("/api/movimentacoes?sku=SKU-1151"));
        Assert.Equal(1, historico.GetArrayLength());
        Assert.Equal("Ajuste (Inventário)", historico[0].GetProperty("tipo_movimentacao").GetString());
        Assert.Equal("CADASTRO", historico[0].GetProperty("documento_ref").GetString());
        Assert.Equal("Administrador", historico[0].GetProperty("responsavel").GetString());
    }

    [Fact]
    public async Task ValidacoesComAsMesmasMensagens()
    {
        using var api = new Api();
        var unidade = await api.Cliente().PostAsJsonAsync("/api/produtos", new
        {
            produto = "X", categoria = "Y", unidade = "XX", id_fornecedor_padrao = "FOR-001",
            estoque_minimo = 1, estoque_maximo = 2, custo_unitario_brl = 1, preco_venda_brl = 2, estoque_atual = 0,
        });
        Assert.Equal(HttpStatusCode.BadRequest, unidade.StatusCode);
        Assert.StartsWith("Unidade inválida", (await Json(unidade)).GetProperty("erro").GetString());

        var cnpj = await api.Cliente().PostAsJsonAsync("/api/fornecedores", new { razao_social = "Teste", cnpj = "123" });
        Assert.Equal("CNPJ deve estar no formato 00.000.000/0000-00.", (await Json(cnpj)).GetProperty("erro").GetString());
    }

    [Fact]
    public async Task SaidaMaiorQueOEstoqueEBarrada()
    {
        using var api = new Api();
        var resposta = await api.Cliente(Api.TokenOperador).PostAsJsonAsync("/api/movimentacoes", new
        {
            sku = "SKU-1010", tipo_movimentacao = "Saída (Venda)", quantidade = 999,
        });

        Assert.Equal(HttpStatusCode.BadRequest, resposta.StatusCode);
        Assert.StartsWith("Estoque insuficiente", (await Json(resposta)).GetProperty("erro").GetString());
    }

    [Fact]
    public async Task OperadorRegistraEntradaEOEstoqueAtualiza()
    {
        using var api = new Api();
        var antes = (await Json(await api.Cliente().GetAsync("/api/produtos/SKU-1010"))).GetProperty("estoque_atual").GetInt32();

        var resposta = await api.Cliente(Api.TokenOperador).PostAsJsonAsync("/api/movimentacoes", new
        {
            sku = "SKU-1010", tipo_movimentacao = "Entrada (Compra)", quantidade = "5", documento_ref = "NF 123",
        });

        Assert.Equal(HttpStatusCode.Created, resposta.StatusCode);
        var movimento = await Json(resposta);
        Assert.Equal(5, movimento.GetProperty("quantidade").GetInt32());
        Assert.Equal("Operador de Estoque", movimento.GetProperty("responsavel").GetString());
        Assert.Matches(@"^MOV-\d{5}$", movimento.GetProperty("id_movimentacao").GetString());

        var depois = (await Json(await api.Cliente().GetAsync("/api/produtos/SKU-1010"))).GetProperty("estoque_atual").GetInt32();
        Assert.Equal(antes + 5, depois);

        // Auditoria gravada pelo serviço C#, com o operador como autor
        Assert.Equal(1, api.Contar("SELECT COUNT(*) FROM auditoria WHERE servico = 'dotnet' AND acao = 'movimentar' AND usuario = 'Operador de Estoque'"));
    }

    [Fact]
    public async Task ProdutoComHistoricoNaoPodeSerExcluido()
    {
        using var api = new Api();
        var resposta = await api.Cliente().DeleteAsync("/api/produtos/SKU-1010");
        Assert.Equal(HttpStatusCode.Conflict, resposta.StatusCode);
    }

    [Fact]
    public async Task CriaFornecedorComProximoCodigo()
    {
        using var api = new Api();
        var resposta = await api.Cliente().PostAsJsonAsync("/api/fornecedores", new
        {
            razao_social = "Nova Distribuidora", cnpj = "99.888.777/0001-66", email = "contato@nova.com", lead_time_dias = "5",
        });

        Assert.Equal(HttpStatusCode.Created, resposta.StatusCode);
        var fornecedor = await Json(resposta);
        Assert.Equal("FOR-016", fornecedor.GetProperty("id_fornecedor").GetString());
        Assert.Equal(5, fornecedor.GetProperty("lead_time_dias").GetInt32());

        var repetido = await api.Cliente().PostAsJsonAsync("/api/fornecedores", new { razao_social = "Outra", cnpj = "99.888.777/0001-66" });
        Assert.Equal(HttpStatusCode.Conflict, repetido.StatusCode);
    }

    [Fact]
    public async Task SwaggerEMetricasSemLogin()
    {
        using var api = new Api();
        var swagger = await api.Cliente(token: null).GetAsync("/swagger/v1/swagger.json");
        Assert.Equal(HttpStatusCode.OK, swagger.StatusCode);
        Assert.Contains("/api/produtos", await swagger.Content.ReadAsStringAsync());

        var metricas = await api.Cliente(token: null).GetAsync("/metrics");
        Assert.Equal(HttpStatusCode.OK, metricas.StatusCode);
        Assert.Contains("# HELP", await metricas.Content.ReadAsStringAsync());
    }

    [Fact]
    public void ConverteUrlDoPostgres()
    {
        var conexao = SmartStock.Cadastros.Dados.Banco.ConverterUrl("postgresql://smart:s%40nha@db:5433/estoque");
        Assert.Contains("Host=db", conexao);
        Assert.Contains("Port=5433", conexao);
        Assert.Contains("Database=estoque", conexao);
        Assert.Contains("Password=s@nha", conexao);
    }

    [Fact]
    public async Task MovimentacoesComLimite()
    {
        using var api = new Api();
        var lista = await Json(await api.Cliente().GetAsync("/api/movimentacoes?limite=5"));
        Assert.Equal(5, lista.GetArrayLength());
        Assert.Equal("MOV-01000", lista[0].GetProperty("id_movimentacao").GetString());
    }
}
