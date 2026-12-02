using System.Globalization;
using System.Text.Json;

namespace SmartStock.Cadastros.Dominio;

/// <summary>
/// Lê e valida os campos de um corpo JSON. Aceita números como texto ("12") ou número (12),
/// como o serviço Python, e devolve as mesmas mensagens de erro.
/// </summary>
public class Campos
{
    private readonly Dictionary<string, JsonElement> _dados;

    public Campos(Dictionary<string, JsonElement>? dados)
    {
        _dados = dados ?? new Dictionary<string, JsonElement>();
    }

    public bool Tem(string campo) =>
        _dados.TryGetValue(campo, out var valor)
        && valor.ValueKind is not (JsonValueKind.Null or JsonValueKind.Undefined)
        && !(valor.ValueKind == JsonValueKind.String && valor.GetString() == "");

    private string Bruto(string campo)
    {
        if (!_dados.TryGetValue(campo, out var valor)) return "";
        return valor.ValueKind switch
        {
            JsonValueKind.String => valor.GetString() ?? "",
            JsonValueKind.Number => valor.GetRawText(),
            JsonValueKind.True => "true",
            JsonValueKind.False => "false",
            _ => "",
        };
    }

    public string Texto(string campo, string rotulo, bool obrigatorio = true, int maximo = 150)
    {
        var valor = Bruto(campo).Trim();
        if (obrigatorio && valor.Length == 0)
            throw new ErroDeNegocio($"Informe {rotulo}.");
        if (valor.Length > maximo)
            throw new ErroDeNegocio($"{Maiuscula(rotulo)} pode ter no máximo {maximo} caracteres.");
        return valor;
    }

    public int Inteiro(string campo, string rotulo, int minimo = 0)
    {
        if (!int.TryParse(Bruto(campo).Trim(), NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out var valor))
            throw new ErroDeNegocio($"Informe {rotulo} como número inteiro.");
        if (valor < minimo)
            throw new ErroDeNegocio($"{Maiuscula(rotulo)} não pode ser menor que {minimo}.");
        return valor;
    }

    public decimal Dinheiro(string campo, string rotulo)
    {
        var texto = Bruto(campo).Trim().Replace(",", ".");
        if (!decimal.TryParse(texto, NumberStyles.Number, CultureInfo.InvariantCulture, out var valor))
            throw new ErroDeNegocio($"Informe {rotulo} como valor numérico.");
        if (valor < 0)
            throw new ErroDeNegocio($"{Maiuscula(rotulo)} não pode ser negativo.");
        return Math.Round(valor, 2, MidpointRounding.AwayFromZero);
    }

    private static string Maiuscula(string texto) =>
        texto.Length == 0 ? texto : char.ToUpper(texto[0], CultureInfo.InvariantCulture) + texto[1..];
}
