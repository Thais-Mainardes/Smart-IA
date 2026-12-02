using System.Text;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using SmartStock.Cadastros.Dados;

namespace SmartStock.Cadastros.Seguranca;

/// <summary>
/// Valida o JWT emitido pelo serviço Python no login (HS256 + a mesma SECRET_KEY).
/// O perfil ("admin" / "operador") vira a role do usuário.
/// </summary>
public static class Autenticacao
{
    public const string Emissor = "smart-stock";
    public const string PoliticaAdmin = "admin";

    public static IServiceCollection AddLoginSmartStock(this IServiceCollection servicos)
    {
        servicos.AddAuthentication(JwtBearerDefaults.AuthenticationScheme).AddJwtBearer();

        // Configurado na primeira requisição: lê SECRET_KEY de variável de ambiente ou appsettings
        servicos.AddOptions<JwtBearerOptions>(JwtBearerDefaults.AuthenticationScheme)
            .Configure<IConfiguration>((opcoes, configuracao) =>
            {
                var segredo = configuracao["SECRET_KEY"] ?? "";
                if (Encoding.UTF8.GetByteCount(segredo) < 32)
                {
                    throw new InvalidOperationException(
                        "Defina SECRET_KEY com pelo menos 32 caracteres (a mesma do serviço Python).");
                }

                opcoes.MapInboundClaims = false;
                opcoes.TokenValidationParameters = new TokenValidationParameters
                {
                    ValidateIssuer = true,
                    ValidIssuer = Emissor,
                    ValidateAudience = false,
                    ValidateLifetime = true,
                    ClockSkew = TimeSpan.FromSeconds(30),
                    ValidateIssuerSigningKey = true,
                    IssuerSigningKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(segredo)),
                    ValidAlgorithms = [SecurityAlgorithms.HmacSha256],
                    NameClaimType = "nome",
                    RoleClaimType = "perfil",
                };

                // Respostas no mesmo formato dos outros serviços: {"erro": "..."}
                opcoes.Events = new JwtBearerEvents
                {
                    OnChallenge = async contexto =>
                    {
                        contexto.HandleResponse();
                        var mensagem = contexto.AuthenticateFailure switch
                        {
                            SecurityTokenExpiredException => "Sua sessão expirou. Entre de novo.",
                            null => "Entre no sistema para continuar.",
                            _ => "Sessão inválida. Entre de novo.",
                        };
                        contexto.Response.StatusCode = StatusCodes.Status401Unauthorized;
                        await contexto.Response.WriteAsJsonAsync(new { erro = mensagem });
                    },
                    OnForbidden = async contexto =>
                    {
                        contexto.Response.StatusCode = StatusCodes.Status403Forbidden;
                        await contexto.Response.WriteAsJsonAsync(new { erro = "Seu perfil não tem permissão para esta ação." });
                    },
                };
            });

        servicos.AddAuthorizationBuilder()
            .AddPolicy(PoliticaAdmin, politica => politica.RequireRole("admin"));

        return servicos;
    }

    /// <summary>Quem está logado (vai como responsável nas movimentações e na auditoria).</summary>
    public static Quem QuemEsta(this HttpContext contexto)
    {
        long? id = long.TryParse(contexto.User.FindFirst("sub")?.Value, out var numero) ? numero : null;
        var ip = contexto.Request.Headers["X-Forwarded-For"].FirstOrDefault()?.Split(',')[0].Trim()
                 ?? contexto.Connection.RemoteIpAddress?.ToString();
        return new Quem(id, contexto.User.FindFirst("nome")?.Value ?? "", ip);
    }
}
