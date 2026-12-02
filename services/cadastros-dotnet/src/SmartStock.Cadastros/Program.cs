// =========================================
// SMART STOCK MANAGER
// Microsserviço de cadastros — C# + ASP.NET Core 8
// =========================================
//
// Produtos, fornecedores e movimentações (entradas, saídas, ajustes).
// Usa o mesmo banco SQLite dos serviços Python e Java e aceita o mesmo JWT do login.

using System.Text.Encodings.Web;
using System.Text.Json;
using Dapper;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.Extensions.Options;
using Microsoft.OpenApi.Models;
using Prometheus;
using SmartStock.Cadastros.Dados;
using SmartStock.Cadastros.Dominio;
using SmartStock.Cadastros.Endpoints;
using SmartStock.Cadastros.Seguranca;
using SmartStock.Cadastros.Servicos;

// custo_unitario_brl → CustoUnitarioBrl
DefaultTypeMap.MatchNamesWithUnderscores = true;

var builder = WebApplication.CreateBuilder(args);

var porta = builder.Configuration["PORT"] ?? "8082";
builder.WebHost.UseUrls($"http://0.0.0.0:{porta}");

builder.Services.ConfigureHttpJsonOptions(opcoes =>
{
    // Mesmo JSON do restante do sistema: id_fornecedor_padrao, valor_estoque_brl...
    opcoes.SerializerOptions.PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower;
    opcoes.SerializerOptions.Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping;
});

// Swagger: /swagger
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(opcoes =>
{
    opcoes.SwaggerDoc("v1", new OpenApiInfo
    {
        Title = "Smart Stock — Cadastros (C#)",
        Version = "v1",
        Description = "Produtos, fornecedores e movimentações. Entre pelo serviço Python (POST /api/login) e use o token em Authorize.",
    });
    var esquema = new OpenApiSecurityScheme
    {
        Type = SecuritySchemeType.Http,
        Scheme = "bearer",
        BearerFormat = "JWT",
        In = ParameterLocation.Header,
        Name = "Authorization",
        Reference = new OpenApiReference { Type = ReferenceType.SecurityScheme, Id = "bearer" },
    };
    opcoes.AddSecurityDefinition("bearer", esquema);
    opcoes.AddSecurityRequirement(new OpenApiSecurityRequirement { [esquema] = Array.Empty<string>() });
});

builder.Services.AddSingleton<Banco>();
builder.Services.AddScoped<CadastroServico>();
builder.Services.AddLoginSmartStock();

var origens = (builder.Configuration["ORIGENS_PERMITIDAS"] ?? "http://localhost:5173,http://127.0.0.1:5500")
    .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
builder.Services.AddCors(cors => cors.AddDefaultPolicy(politica =>
    politica.WithOrigins(origens).WithHeaders("Content-Type", "Authorization").WithMethods("GET", "POST", "PUT", "DELETE")));

var app = builder.Build();

// Falha logo na subida (com mensagem clara) se faltar SECRET_KEY ou o banco
app.Services.GetRequiredService<IOptionsMonitor<JwtBearerOptions>>().Get(JwtBearerDefaults.AuthenticationScheme);
app.Services.GetRequiredService<Banco>();

// Regras de negócio violadas → {"erro": "..."} com o status certo
app.Use(async (contexto, proximo) =>
{
    try
    {
        await proximo(contexto);
    }
    catch (ErroDeNegocio erro) when (!contexto.Response.HasStarted)
    {
        contexto.Response.StatusCode = erro.Status;
        await contexto.Response.WriteAsJsonAsync(new { erro = erro.Message });
    }
    catch (BadHttpRequestException) when (!contexto.Response.HasStarted)
    {
        contexto.Response.StatusCode = StatusCodes.Status400BadRequest;
        await contexto.Response.WriteAsJsonAsync(new { erro = "Corpo da requisição inválido." });
    }
});

app.UseSwagger();
app.UseSwaggerUI();

app.UseRouting();
app.UseHttpMetrics();      // métricas HTTP para o Prometheus
app.UseCors();
app.UseAuthentication();
app.UseAuthorization();
app.MapCadastros();
app.MapMetrics();          // GET /metrics

app.Run();

// Visível para os testes de integração (WebApplicationFactory<Program>)
public partial class Program { }
