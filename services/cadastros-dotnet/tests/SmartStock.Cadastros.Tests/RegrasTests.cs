using System.Text.Json;
using SmartStock.Cadastros.Dominio;
using Xunit;

namespace SmartStock.Cadastros.Tests;

public class RegrasTests
{
    [Theory]
    [InlineData(0, 40, "Vermelho (Sem Estoque)")]
    [InlineData(14, 40, "Vermelho (Crítico)")]
    [InlineData(40, 40, "Âmbar (Estoque Baixo)")]
    [InlineData(41, 40, "Verde (Normal)")]
    public void StatusDoEstoqueSegueAsViewsDoBanco(int atual, int minimo, string esperado) =>
        Assert.Equal(esperado, Regras.StatusEstoque(atual, minimo));

    [Theory]
    [InlineData(14, 40, "low")]
    [InlineData(30, 40, "warning")]
    [InlineData(80, 40, "normal")]
    public void ChaveDoStatusParaAsTelas(int atual, int minimo, string esperado) =>
        Assert.Equal(esperado, Regras.ChaveStatus(atual, minimo));

    [Fact]
    public void CamposAceitamNumeroComoTextoEValidam()
    {
        var campos = new Campos(JsonSerializer.Deserialize<Dictionary<string, JsonElement>>(
            """{"minimo": "12", "custo": "10,555", "vazio": "", "negativo": -1}"""));

        Assert.Equal(12, campos.Inteiro("minimo", "o mínimo"));
        Assert.Equal(10.56m, campos.Dinheiro("custo", "o custo"));
        Assert.False(campos.Tem("vazio"));
        var erro = Assert.Throws<ErroDeNegocio>(() => campos.Inteiro("negativo", "o estoque mínimo"));
        Assert.Equal("O estoque mínimo não pode ser menor que 0.", erro.Message);
        Assert.Equal("Informe o nome do produto.", Assert.Throws<ErroDeNegocio>(() => campos.Texto("produto", "o nome do produto")).Message);
    }
}
