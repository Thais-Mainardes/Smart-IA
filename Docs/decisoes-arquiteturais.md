# Decisões Arquiteturais

Este documento registra as principais decisões técnicas tomadas durante o desenvolvimento do Smart Stock Manager.

O objetivo é manter um histórico das decisões do projeto e explicar os motivos técnicos por trás de cada escolha.

---

## ADR-001 — Arquitetura em camadas

### Status

Aceita

### Contexto

O sistema precisa possuir uma separação clara entre interface, regras de negócio e acesso aos dados.

Uma aplicação de estoque possui diferentes responsabilidades, como apresentação das informações, validação das operações e persistência dos dados.

### Decisão

Será utilizada uma arquitetura em camadas.

A aplicação será organizada conceitualmente em:

- Frontend
- API
- Regras de negócio
- Acesso aos dados
- Banco de dados

### Estrutura planejada

```text
Frontend
    ↓
API REST
    ↓
Regras de negócio
    ↓
Acesso aos dados
    ↓
SQL Server
### Evolução

Mantida como base conceitual. A forma de implementar mudou nas decisões abaixo: o backend virou
Python + microsserviços Java e C# (ADR-002) e o banco, SQLite/PostgreSQL (ADR-004).

---

## ADR-002 — Microsserviços em três linguagens atrás de um gateway

### Status

Aceita

### Contexto

O projeto também é portfólio: precisa mostrar Python, Java e C# trabalhando juntos, mas sem complicar
quem só quer rodar o sistema na própria máquina.

### Decisão

- **Python + Flask** (`ai/`): login, Smart AI, previsão, relatórios, planilhas, auditoria. Implementa todas as rotas.
- **Java 21 + Spring Boot** (`services/compras-java`): pedidos de compra.
- **C# + ASP.NET Core 8** (`services/cadastros-dotnet`): produtos, fornecedores e movimentações.
- **Nginx** (`gateway/`) recebe tudo numa porta e encaminha por caminho.

### Consequências

- Localmente roda só o Python (um clique). No Docker, cada serviço cuida do seu domínio.
- Os três serviços dividem o mesmo banco e as mesmas regras; os testes de integração do CI garantem que
  as respostas batem.
- Rotas novas no Python precisam evitar os caminhos que o gateway manda para Java e C#.

---

## ADR-003 — Autenticação com JWT compartilhado

### Status

Aceita

### Decisão

O Python emite um JWT HS256 assinado com `SECRET_KEY` (mínimo de 32 caracteres). Java e C# validam o mesmo
token com a mesma chave. O token carrega `ver`, comparado com `usuarios.versao_token` a cada requisição.

### Consequências

- Nenhum serviço precisa chamar outro para saber quem é o usuário.
- Trocar a senha ou "sair de todos os dispositivos" derruba os tokens antigos na hora.
- A `SECRET_KEY` vira segredo crítico: fica no `.env`, nunca no repositório.

---

## ADR-004 — SQLite no dia a dia, PostgreSQL em produção, com migrations

### Status

Aceita

### Contexto

O SQL Server do ADR-001 exigia instalação pesada para quem só quer testar. Uma empresa, por outro lado,
precisa de um banco servidor, com backup e acesso simultâneo.

### Decisão

- Uma camada de conexão (`app/database/conexao.py`) fala SQLite e PostgreSQL com o mesmo código.
- Migrations numeradas (`migracoes.py`) com controle em `schema_migrations` e trava no PostgreSQL.
- A suíte de testes roda nos dois bancos no CI.

### Consequências

- Rodar localmente não exige instalar banco nenhum.
- Mudanças de estrutura são versionadas e aplicadas sozinhas, sem script manual.

---

## ADR-005 — IA local primeiro, OpenAI opcional

### Status

Aceita

### Decisão

O Smart AI tem um motor local (entende português, consulta o banco por ferramentas) que funciona sem
internet e sem custo. Com `OPENAI_API_KEY`, o modelo da OpenAI usa **as mesmas ferramentas** por
*function calling*.

### Consequências

- O sistema nunca fica sem assistente, e a chave da OpenAI não é obrigatória.
- Os números vêm sempre do banco, mesmo com o modelo externo: ele escolhe a ferramenta, não inventa dados.

---

## ADR-006 — Front-end em HTML, CSS e JavaScript puros

### Status

Aceita (revisar se o front crescer)

### Decisão

As telas não usam framework nem etapa de build. O design system fica em CSS (tokens + `layout.css`)
e cada tela tem seu script.

### Consequências

- Abre direto no navegador e é servido pelo próprio Flask.
- Uma migração para React + TypeScript está nas próximas ideias, quando o número de telas justificar.
