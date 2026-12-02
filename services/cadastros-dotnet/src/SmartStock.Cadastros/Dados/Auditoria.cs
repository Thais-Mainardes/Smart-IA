using System.Data;
using System.Data.Common;
using System.Text.Json;
using Dapper;

namespace SmartStock.Cadastros.Dados;

/// <summary>Quem está fazendo a alteração (vem do token e da requisição).</summary>
public record Quem(long? Id, string Nome, string? Ip);

/// <summary>
/// Grava na mesma tabela de auditoria dos outros serviços (coluna servico = 'dotnet'),
/// dentro da transação da alteração.
/// </summary>
public static class Auditoria
{
    public static void Registrar(DbConnection conexao, IDbTransaction transacao, Banco banco, Quem quem,
        string acao, string entidade, string? chave, object? antes = null, object? depois = null)
    {
        conexao.Execute("""
            INSERT INTO auditoria (data_hora, id_usuario, usuario, acao, entidade, chave, antes, depois, ip, servico)
            VALUES (@dataHora, @idUsuario, @usuario, @acao, @entidade, @chave, @antes, @depois, @ip, 'dotnet')
            """,
            new
            {
                dataHora = banco.Agora(),
                idUsuario = quem.Id,
                usuario = quem.Nome,
                acao,
                entidade,
                chave,
                antes = antes is null ? null : JsonSerializer.Serialize(antes),
                depois = depois is null ? null : JsonSerializer.Serialize(depois),
                ip = quem.Ip,
            },
            transacao);
    }

    /// <summary>Só os campos que mudaram: ({campo: antigo}, {campo: novo}).</summary>
    public static (Dictionary<string, object?> Antes, Dictionary<string, object?> Depois) Diferencas(
        IDictionary<string, object?> antes, IDictionary<string, object?> depois)
    {
        var a = new Dictionary<string, object?>();
        var d = new Dictionary<string, object?>();
        foreach (var (campo, novo) in depois)
        {
            if (antes.TryGetValue(campo, out var antigo) && !Equals(Convert.ToString(antigo, System.Globalization.CultureInfo.InvariantCulture),
                    Convert.ToString(novo, System.Globalization.CultureInfo.InvariantCulture)))
            {
                a[campo] = antigo;
                d[campo] = novo;
            }
        }
        return (a, d);
    }
}
