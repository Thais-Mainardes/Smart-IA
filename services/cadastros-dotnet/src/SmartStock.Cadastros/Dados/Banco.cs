using System.Data.Common;
using Microsoft.Data.Sqlite;
using Npgsql;

namespace SmartStock.Cadastros.Dados;

/// <summary>
/// Conexão com o banco compartilhado pelos três serviços:
/// PostgreSQL (DATABASE_URL=postgresql://usuario:senha@servidor:5432/banco) ou o arquivo SQLite (DB_PATH).
/// </summary>
public class Banco
{
    private readonly string _conexao;

    public bool Postgres { get; }

    public Banco(IConfiguration configuracao)
    {
        var url = configuracao["DATABASE_URL"];
        if (!string.IsNullOrWhiteSpace(url) && (url.StartsWith("postgresql://") || url.StartsWith("postgres://")))
        {
            Postgres = true;
            _conexao = ConverterUrl(url);
            return;
        }

        var caminho = configuracao["DB_PATH"];
        if (string.IsNullOrWhiteSpace(caminho))
        {
            caminho = ProcurarBancoDoProjeto() ?? "smart_stock.db";
        }

        if (!File.Exists(caminho))
        {
            throw new InvalidOperationException(
                $"Banco não encontrado em {caminho}. Rode o serviço Python uma vez (python server.py) ou defina DB_PATH/DATABASE_URL.");
        }

        _conexao = new SqliteConnectionStringBuilder
        {
            DataSource = caminho,
            Mode = SqliteOpenMode.ReadWrite,
            DefaultTimeout = 10,
            ForeignKeys = true,
        }.ToString();
    }

    /// <summary>postgresql://usuario:senha@servidor:5432/banco → string de conexão do Npgsql.</summary>
    public static string ConverterUrl(string url)
    {
        var uri = new Uri(url);
        var credenciais = uri.UserInfo.Split(':', 2);
        return new NpgsqlConnectionStringBuilder
        {
            Host = uri.Host,
            Port = uri.Port > 0 ? uri.Port : 5432,
            Database = uri.AbsolutePath.TrimStart('/'),
            Username = Uri.UnescapeDataString(credenciais[0]),
            Password = credenciais.Length > 1 ? Uri.UnescapeDataString(credenciais[1]) : null,
        }.ConnectionString;
    }

    /// <summary>Sem DB_PATH: sobe as pastas até achar ai/data/smart_stock.db (rodando de dentro do repositório).</summary>
    private static string? ProcurarBancoDoProjeto()
    {
        foreach (var inicio in new[] { Directory.GetCurrentDirectory(), AppContext.BaseDirectory })
        {
            for (var pasta = new DirectoryInfo(inicio); pasta is not null; pasta = pasta.Parent)
            {
                var candidato = Path.Combine(pasta.FullName, "ai", "data", "smart_stock.db");
                if (File.Exists(candidato)) return candidato;
            }
        }
        return null;
    }

    public DbConnection Abrir()
    {
        if (Postgres)
        {
            var postgres = new NpgsqlConnection(_conexao);
            postgres.Open();
            return postgres;
        }

        var sqlite = new SqliteConnection(_conexao);
        sqlite.Open();
        using var pragma = sqlite.CreateCommand();
        pragma.CommandText = "PRAGMA busy_timeout = 10000;";
        pragma.ExecuteNonQuery();
        return sqlite;
    }

    /// <summary>"Agora" no formato de cada banco: TIMESTAMP no PostgreSQL, texto no SQLite (como o Python grava).</summary>
    public object Agora() =>
        Postgres ? DateTime.Now : DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss");
}
