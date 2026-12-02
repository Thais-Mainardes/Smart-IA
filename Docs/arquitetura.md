# Arquitetura do Smart Stock Manager

## 1. Visão geral

O Smart Stock Manager é um sistema de gestão de estoque com previsão de demanda, compras automáticas,
relatórios e um assistente de IA (Smart AI) que responde em português com os dados do banco.

Ele roda de dois jeitos:

| Modo | Como sobe | Para quê |
| --- | --- | --- |
| **Monolito Python** | `INICIAR.bat` / `python ai/server.py` / Render | Uso local, demonstração online, desenvolvimento |
| **Microsserviços** | `docker compose up` | Ambiente "de empresa": três linguagens, PostgreSQL, gateway, métricas |

O servidor Python implementa **todas** as rotas. No modo microsserviços o gateway passa parte delas
para os serviços Java e C#, que usam o mesmo banco e o mesmo token.

## 2. Componentes

```text
                         Navegador (HTML + CSS + JavaScript)
                                       │
                          Nginx gateway  :8080  (docker compose)
           ┌───────────────────────────┼──────────────────────────────┐
           │                           │                              │
  /api/pedidos, /api/compras   /api/produtos, /api/fornecedores,   todo o resto
           │                   /api/movimentacoes, /api/cadastros     │
           ▼                           ▼                              ▼
  compras-java                 cadastros-dotnet                  python-ai
  Java 21 · Spring Boot 3      C# · ASP.NET Core 8 · Dapper      Python · Flask
  pedidos de compra            produtos, fornecedores,           login, IA, previsão, relatórios,
                               movimentações                     planilhas, busca, auditoria, LGPD
           └───────────────────────────┼──────────────────────────────┘
                                       ▼
                     PostgreSQL 16  (SQLite no modo monolito)
                                       │
                 Prometheus  ──►  Grafana          backup diário (pg_dump)
```

| Pasta | O que tem |
| --- | --- |
| `Frontend/` | Telas em HTML/CSS/JS puro, design system em `css/tokens.css` e `css/layout.css` |
| `ai/` | Servidor Flask, Smart AI, previsão, relatórios, migrations, testes (pytest) |
| `services/compras-java/` | Microsserviço de pedidos de compra (Maven, JUnit) |
| `services/cadastros-dotnet/` | Microsserviço de cadastros (xUnit) |
| `gateway/` | `nginx.conf` que junta tudo numa porta |
| `monitoramento/` | Prometheus, dashboard do Grafana e script de backup |
| `e2e/` | Testes de ponta a ponta com Playwright (navegador de verdade) |

## 3. Camadas do servidor Python

```text
server.py                 rotas HTTP, login (JWT), permissões, limites, cabeçalhos de segurança
app/core/                 regras: previsão (forecast), relatórios, Smart AI (nlp, ai_tools, smart_ai),
                          busca global e notificações (central)
app/services/             integrações: OpenAI, PDF/Excel, planilhas, e-mail, modo demonstração
app/database/             acesso a dados: conexão SQLite/PostgreSQL, migrations, auditoria, backup
app/observabilidade/      /metrics (Prometheus) e Swagger (/api/docs)
```

Regras de negócio levantam `ErroDeNegocio`, que o servidor transforma em `{"erro": "..."}` com o status certo.

## 4. Segurança

- **Login com JWT** (HS256, 12 h). O token leva `ver`, comparado com `usuarios.versao_token`:
  trocar a senha ou "sair de todos os dispositivos" invalida os tokens antigos.
- **Perfis**: `admin` (tudo) e `operador` (movimenta, recebe pedidos, consulta).
- **Senhas**: hash scrypt (Werkzeug), política mínima, troca obrigatória no primeiro acesso, bloqueio após 5 erros,
  redefinição por e-mail com token de uso único.
- **Cabeçalhos**: CSP, `X-Frame-Options`, `nosniff`, `Referrer-Policy`; CORS restrito.
- **Auditoria**: toda alteração grava quem, quando, o que mudou (antes/depois) e de qual serviço.
- **LGPD**: página de privacidade, anonimização de usuários, retenção configurável da auditoria.

## 5. Fluxo de uma compra

```text
Movimentações ─► previsão de demanda (média móvel ponderada + sazonalidade)
             ─► ponto de pedido = consumo diário × prazo do fornecedor + estoque de segurança
             ─► sugestões agrupadas por fornecedor
             ─► pedido (Aberto) ─► Enviado (PDF/Excel) ─► Recebido (gera as entradas no estoque)
```

## 6. Smart AI

1. **Motor local** (sempre disponível): entende a pergunta (`nlp.py`), chama ferramentas que consultam o
   banco (`ai_tools.py`) e monta a resposta com tabelas, ações e sugestões.
2. **OpenAI** (opcional, com `OPENAI_API_KEY`): o modelo recebe as mesmas 13 ferramentas por *function calling*.
   Ele nunca inventa números: os dados vêm sempre das ferramentas.

As conversas ficam no banco (`conversas`, `mensagens_ia`), por usuário.

## 7. Observabilidade

- `/metrics` em cada serviço (Prometheus), bloqueado no gateway.
- Dashboard pronto no Grafana (`monitoramento/grafana`).
- Logs estruturados com usuário, rota, status e tempo de resposta.
