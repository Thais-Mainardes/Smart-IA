# Desenvolvimento do Smart Stock Manager

Guia para rodar, testar e evoluir o projeto.

## 1. Rodar

| Jeito | Comando | Endereço |
| --- | --- | --- |
| Um clique (Windows) | dois cliques em `INICIAR.bat` | abre o navegador sozinho |
| Linux / macOS | `./iniciar.sh` | http://127.0.0.1:5000 |
| Manual | `cd ai && python -m venv venv && venv\Scripts\activate && pip install -r requirements.txt && python server.py` | http://127.0.0.1:5000 |
| Todos os serviços | `docker compose --env-file ai/.env up -d --build` | http://localhost:8080 (Grafana em :3000) |

Acessos iniciais: `admin@smartstock.com` e `operador@smartstock.com`, senha `123456` (o sistema pede a troca no primeiro acesso).

Variáveis úteis (`ai/.env`, modelo em `ai/.env.example`):

| Variável | Para quê |
| --- | --- |
| `SECRET_KEY` | Assina os tokens (32+ caracteres). O `INICIAR.bat` cria uma sozinho |
| `DATABASE_URL` | Usar PostgreSQL em vez do SQLite |
| `OPENAI_API_KEY`, `USAR_IA=true` | Smart AI com OpenAI (sem isso, usa o motor local) |
| `SMTP_*` | Envio real dos e-mails de redefinição de senha |
| `MODO_DEMO=true` | Demonstração pública: contas protegidas e banco que volta ao original todo dia |

## 2. Testar

```bash
# Python (unitários + API) — SQLite
cd ai && python -m pytest -q

# A mesma suíte no PostgreSQL
PG_TESTE_URL=postgresql://postgres:senha@127.0.0.1:5432/postgres python -m pytest -q

# Ponta a ponta, num navegador de verdade
pip install -r e2e/requirements.txt && python -m playwright install chromium
python -m pytest e2e -q

# Java e C#
cd services/compras-java && mvn test
cd services/cadastros-dotnet && dotnet test
```

O GitHub Actions (`.github/workflows/ci.yml`) roda tudo isso a cada push, mede a cobertura do Python e,
no fim, sobe o `docker compose` inteiro e testa as rotas pelo gateway.

## 3. Onde mexer

| Quero… | Arquivo |
| --- | --- |
| Uma rota nova na API | `ai/server.py` (+ teste em `ai/tests/`) |
| Uma regra de estoque | `ai/app/database/stock_db.py` |
| Uma pergunta nova no Smart AI | `ai/app/core/nlp.py` (intenção) e `ai/app/core/ai_tools.py` (ferramenta) |
| Mudar o banco | nova função em `ai/app/database/migracoes.py` (nunca editar uma migration já publicada) |
| Mudar cores | variáveis `--dash-*` em `Frontend/css/shell.css` |
| Mudar o layout | `Frontend/css/layout.css` (celular: seção "CELULAR", até 700 px) |
| Menu lateral / inferior | `Frontend/js/central.js` (comportamento) e o HTML do `<aside>` em cada tela |
| Uma tela nova | copie uma página parecida, inclua `api.js`, `session.js`, `central.js` e o script da tela |

Rotas novas no Python não podem começar com `/api/pedidos`, `/api/compras`, `/api/produtos`,
`/api/fornecedores`, `/api/movimentacoes` ou `/api/cadastros`: no Docker o gateway manda esses caminhos
para os serviços Java e C#.

## 4. Padrões

- Código e mensagens em português; nomes claros em vez de comentários.
- Erros de regra de negócio: `raise ErroDeNegocio("mensagem para a pessoa", status)`.
- Toda alteração de dado passa por `auditoria.registrar(...)`.
- Commits no formato `tipo: descrição` (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`).

## 5. Histórico

| Etapa | Entregas |
| --- | --- |
| 1. Planejamento | Arquitetura, modelo de dados, script SQL inicial |
| 2. Telas | Dashboard, produtos, movimentações, fornecedores, design system |
| 3. Smart AI | Motor local em português + OpenAI com *function calling* |
| 4. Compras | Previsão de demanda, ponto de pedido, pedidos com PDF/Excel, relatórios (curva ABC, giro) |
| 5. Acesso | Login JWT, perfis admin/operador |
| 6. Microsserviços | Java (Spring Boot), C# (ASP.NET Core), gateway Nginx, Docker, CI |
| 7. Pronto para empresa | PostgreSQL + migrations, auditoria, segurança de senha, LGPD, Swagger, Prometheus/Grafana, backup |
| 8. Produtividade | Layout limpo, busca global (Ctrl+K), notificações, importação/exportação Excel, painel do fornecedor |
| 9. Vitrine | Modo demonstração, deploy no Render, testes e2e com Playwright, cobertura no CI |
| 10. Layout e celular | Versão mobile completa, "Para hoje", ordenação, esqueleto de carregamento, tour, tema escuro novo |

Próximas ideias: NF-e de entrada, vários depósitos, lotes e validade, custo médio, aprovação de compras,
app React + TypeScript, leitor de código de barras no celular, infraestrutura no Azure com Terraform.
