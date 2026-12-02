# Cadastros — C# + ASP.NET Core 8

Microsserviço de **produtos, fornecedores e movimentações** do Smart Stock Manager.

- **Minimal APIs** + **Dapper** sobre o mesmo banco dos serviços Python e Java: **PostgreSQL** (Npgsql, com `DATABASE_URL`) ou **SQLite** (`DB_PATH`)
- **Auditoria** na mesma tabela dos outros serviços (`servico = 'dotnet'`)
- **Swagger** em `/swagger` (Swashbuckle) e métricas em `/metrics` (prometheus-net)
- Mesmas regras do sistema: estoque inicial e edição de estoque viram "Ajuste (Inventário)", saída não deixa o estoque
  negativo, entrada não passa do máximo, produto com histórico não pode ser excluído, CNPJ validado
- Login: valida o **JWT** emitido pelo Python (`Microsoft.AspNetCore.Authentication.JwtBearer`, HS256, mesma `SECRET_KEY`);
  o perfil vira a *role* e as rotas de escrita de cadastro exigem a política `admin`
- Mesmo JSON (snake_case) e mesmas mensagens de erro do Python, para o gateway poder encaminhar as rotas para cá

## Rodar

```bash
cd services/cadastros-dotnet
export SECRET_KEY="a-mesma-chave-do-servico-python-com-32+-caracteres"
export DB_PATH=../../ai/data/smart_stock.db   # sem DB_PATH, ele procura ai/data/smart_stock.db subindo as pastas
# ou, no PostgreSQL: export DATABASE_URL=postgresql://smartstock:senha@localhost:5432/smartstock
dotnet run --project src/SmartStock.Cadastros
```

Sobe em `http://localhost:8082`. Testes (xUnit, com a base real de 150 produtos e tokens gerados pelo Python):

```bash
dotnet test
```

## Rotas

| Método | Rota | Quem |
| --- | --- | --- |
| GET | `/api/produtos` · `/api/produtos/{sku}` | todos |
| POST · PUT · DELETE | `/api/produtos` · `/api/produtos/{sku}` | admin |
| GET | `/api/movimentacoes?sku=&limite=` | todos |
| POST | `/api/movimentacoes` | todos (o responsável é o usuário logado) |
| GET | `/api/fornecedores` | todos |
| POST | `/api/fornecedores` | admin |
| GET | `/api/cadastros/saude` | sem login |

## Estrutura

```
src/SmartStock.Cadastros/
├── Program.cs               configuração, JSON snake_case, tratamento de erros
├── Dominio/                 Regras (status, unidades, tipos), Campos (validação), ErroDeNegocio
├── Dados/                   Banco (SQLite), modelos
├── Servicos/                CadastroServico (regras + transações)
├── Seguranca/               JWT e política admin
└── Endpoints/               rotas
tests/SmartStock.Cadastros.Tests/   xUnit + WebApplicationFactory
```
