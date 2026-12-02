using System.Text.Json;
using SmartStock.Cadastros.Dominio;
using SmartStock.Cadastros.Seguranca;
using SmartStock.Cadastros.Servicos;

namespace SmartStock.Cadastros.Endpoints;

/// <summary>Mesmas rotas e mesmo JSON do serviço Python, para o gateway poder encaminhar para cá.</summary>
public static class Rotas
{
    public static void MapCadastros(this WebApplication app)
    {
        app.MapGet("/api/cadastros/saude", () => Results.Ok(new { online = true, servico = "cadastros-dotnet" }))
            .AllowAnonymous();

        var api = app.MapGroup("/api").RequireAuthorization().WithTags("Cadastros");

        // ---------- Produtos ----------
        api.MapGet("/produtos", (CadastroServico servico) => Results.Ok(servico.ListarProdutos()));

        api.MapGet("/produtos/{sku}", (string sku, CadastroServico servico) => Results.Ok(servico.BuscarProduto(sku)));

        api.MapPost("/produtos", (Dictionary<string, JsonElement> corpo, CadastroServico servico, HttpContext contexto) =>
                Results.Json(servico.CriarProduto(new Campos(corpo), contexto.QuemEsta()), statusCode: StatusCodes.Status201Created))
            .RequireAuthorization(Autenticacao.PoliticaAdmin);

        api.MapPut("/produtos/{sku}", (string sku, Dictionary<string, JsonElement> corpo, CadastroServico servico, HttpContext contexto) =>
                Results.Ok(servico.AtualizarProduto(sku, new Campos(corpo), contexto.QuemEsta())))
            .RequireAuthorization(Autenticacao.PoliticaAdmin);

        api.MapDelete("/produtos/{sku}", (string sku, CadastroServico servico, HttpContext contexto) =>
            {
                servico.ExcluirProduto(sku, contexto.QuemEsta());
                return Results.Ok(new { excluido = true });
            })
            .RequireAuthorization(Autenticacao.PoliticaAdmin);

        // ---------- Movimentações ----------
        api.MapGet("/movimentacoes", (string? sku, int? limite, CadastroServico servico) =>
            Results.Ok(servico.ListarMovimentacoes(sku, limite)));

        // O responsável é sempre quem está logado.
        api.MapPost("/movimentacoes", (Dictionary<string, JsonElement> corpo, CadastroServico servico, HttpContext contexto) =>
            Results.Json(servico.RegistrarMovimentacao(new Campos(corpo), contexto.QuemEsta()), statusCode: StatusCodes.Status201Created));

        // ---------- Fornecedores ----------
        api.MapGet("/fornecedores", (CadastroServico servico) => Results.Ok(servico.ListarFornecedores()));

        api.MapPost("/fornecedores", (Dictionary<string, JsonElement> corpo, CadastroServico servico, HttpContext contexto) =>
                Results.Json(servico.CriarFornecedor(new Campos(corpo), contexto.QuemEsta()), statusCode: StatusCodes.Status201Created))
            .RequireAuthorization(Autenticacao.PoliticaAdmin);
    }
}
