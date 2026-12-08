<div align="center">

# Smart Stock Manager

**Gestão de estoque com previsão de demanda, compras automáticas e um assistente de IA em português.**

[![CI](https://github.com/Thais-Mainardes/Smart-IA/actions/workflows/ci.yml/badge.svg)](https://github.com/Thais-Mainardes/Smart-IA/actions/workflows/ci.yml)
[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Java](https://img.shields.io/badge/Java-21-ED8B00?logo=openjdk&logoColor=white)
![C#](https://img.shields.io/badge/C%23-.NET%208-512BD4?logo=dotnet&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Playwright](https://img.shields.io/badge/testes-pytest%20%C2%B7%20JUnit%20%C2%B7%20xUnit%20%C2%B7%20Playwright-2EAD33)

[Ver funcionando](#demonstração-online) · [Rodar em 1 clique](#como-rodar) · [Arquitetura](Docs/arquitetura.md) · [Decisões técnicas](Docs/decisoes-arquiteturais.md)

<img src="Docs/imagens/demo.gif" alt="Demonstração do Smart Stock Manager: dashboard, busca global, painel do fornecedor e compras" width="880">

</div>

## Por que este projeto

Estoque parado custa dinheiro e estoque zerado perde venda. O Smart Stock Manager olha o histórico de
saídas, calcula **quando e quanto comprar** de cada fornecedor, gera os pedidos e acompanha a entrega,
com um assistente que responde perguntas como *"o que está acabando?"* ou *"o que preciso comprar da Nexus?"*.

Foi construído como um sistema de empresa: três linguagens, banco PostgreSQL com migrations, auditoria,
LGPD, observabilidade, testes automatizados e CI.

## Destaques

| | |
| --- | --- |
| 📈 **Previsão e compras** | Demanda diária, estoque de segurança, ponto de pedido e pedidos por fornecedor (PDF/Excel) |
| ✦ **Smart AI** | Motor local em português + OpenAI com *function calling*: os números vêm sempre do banco |
| 🔎 **Busca global** | `Ctrl + K` encontra produtos, fornecedores, pedidos, telas e ações |
| 🔔 **Notificações** | Sem estoque, compras e entregas atrasadas, saídas fora do padrão, bloqueios de login |
| 📊 **Planilhas** | Exporta o catálogo para Excel, edita e importa de volta com validação linha a linha |
| 🏭 **Painel do fornecedor** | Entregas no prazo, prazo real × cadastrado, produtos e pedidos |
| 🔐 **Pronto para empresa** | JWT, perfis, bloqueio de senha, auditoria, LGPD, Swagger, Prometheus/Grafana, backup |
| 🖼️ **Fotos dos produtos** | Envio pelo detalhe ou cadastro (arrastar, colar ou câmera do celular), convertidas para WebP; sem foto, ícone da categoria |
| 📱 **Celular de verdade** | Menu inferior, tabelas que viram cartões, filtros recolhidos e Smart AI em tela cheia |
| 🧩 **3 linguagens** | Python (Flask), Java (Spring Boot) e C# (ASP.NET Core) atrás de um gateway Nginx |

## Telas

| Dashboard | Busca global (`Ctrl + K`) |
| --- | --- |
| ![Dashboard](Docs/imagens/dashboard.png) | ![Busca global](Docs/imagens/busca.png) |
| **Compras e reposição** | **Smart AI** |
| ![Compras](Docs/imagens/compras.png) | ![Smart AI](Docs/imagens/smart-ai.png) |
| **Painel do fornecedor** | **Relatórios (curva ABC, giro, estoque parado)** |
| ![Fornecedor](Docs/imagens/fornecedor.png) | ![Relatórios](Docs/imagens/relatorios.png) |
| **Produtos, importação e exportação** | **Tema escuro** |
| ![Produtos](Docs/imagens/produtos.png) | ![Tema escuro](Docs/imagens/dashboard-escuro.png) |

### No celular

Menu inferior com os atalhos do dia a dia, tabelas em cartões e movimentação em dois toques.

![Smart Stock Manager no celular](Docs/imagens/celular.png)

## Demonstração online

O arquivo [`render.yaml`](render.yaml) publica o sistema no [Render](https://render.com) (plano gratuito):
**New → Blueprint →** escolha este repositório. Ele sobe com `MODO_DEMO=true`:

- a tela de login mostra as contas de demonstração (um clique para entrar);
- trocar senha, criar usuários, backups e LGPD ficam bloqueados;
- o banco volta ao original todo dia, então dá para testar à vontade.

<!-- Depois de publicar, troque pela sua URL: **Acesse:** https://smart-stock-manager.onrender.com -->

# Tecnologias

| Parte | Linguagem e stack | Pasta |
| --- | --- | --- |
| Login, IA, previsão, relatórios | **Python** · Flask, PyJWT, openpyxl, reportlab, OpenAI (opcional) | `ai/` |
| Compras (pedidos) | **Java 21** · Spring Boot 3, JdbcClient, perfil **Oracle** | `services/compras-java/` |
| Cadastros e movimentações | **C#** · ASP.NET Core 8 (Minimal APIs), Dapper | `services/cadastros-dotnet/` |
| Telas | HTML, CSS, JavaScript, Chart.js | `Frontend/` |
| Banco | **SQL** · PostgreSQL (produção), SQLite (local) e Oracle | `ai/app/database/migracoes.py`, `services/compras-java/db/oracle/` |
| Infra | Docker Compose, Nginx (gateway), Prometheus, Grafana, GitHub Actions | raiz, `gateway/`, `monitoramento/` |

Testes: pytest no SQLite **e** no PostgreSQL (Python), JUnit 5 + MockMvc (Java), xUnit + WebApplicationFactory (C#).

# Arquitetura

O sistema roda de dois jeitos:

- **Simples** — só o serviço Python (`python server.py`): ele tem todas as rotas e serve as telas. É o jeito de desenvolver no dia a dia.
- **Microsserviços** — `docker compose up`: um gateway Nginx recebe tudo na porta 8080 e manda cada rota para o serviço dono dela.

```mermaid
flowchart LR
    U[Navegador] --> G[Gateway Nginx :8080]
    G -- "/api/produtos · /api/fornecedores · /api/movimentacoes" --> N["C# · ASP.NET Core<br/>cadastros :8082"]
    G -- "/api/pedidos" --> J["Java · Spring Boot<br/>compras :8081"]
    G -- "telas · login · /api/chat · /api/previsao · relatórios · PDF/Excel" --> P["Python · Flask<br/>IA e análises :5000"]
    J -- "GET /api/previsao (token do usuário)" --> P
    P --- D[(PostgreSQL)]
    J --- D
    N --- D
    J -. "perfil oracle" .- O[(Oracle Database)]
    M[Prometheus + Grafana] -. métricas .-> P
    M -. métricas .-> J
    M -. métricas .-> N
    B[Backup diário] -. pg_dump .-> D
```

- **Login único:** o Python emite um **JWT** (HS256). Java e C# validam o mesmo token com a mesma `SECRET_KEY`, e o perfil (admin/operador) vale nos três.
- **Mesmo contrato:** os três serviços devolvem o mesmo JSON (snake_case) e as mesmas mensagens de erro, então as telas não sabem qual serviço respondeu. O gateway marca a resposta com o cabeçalho `X-Servico`.
- **Comunicação entre serviços:** o Java pede a previsão de demanda ao Python por HTTP para montar as sugestões de compra.
- **Banco compartilhado:** PostgreSQL no Docker (SQLite em modo WAL no computador local). O serviço Java também roda em **Oracle** (`SPRING_PROFILES_ACTIVE=oracle`, esquema em `services/compras-java/db/oracle/schema.sql`).
- **Auditoria única:** os três serviços gravam na mesma trilha de auditoria (coluna `servico`).
- **Observabilidade:** cada serviço expõe métricas para o Prometheus; o Grafana já sobe com o painel "Smart Stock Manager".

# Funcionalidades

- Cadastro de produtos e fornecedores
- Entradas, saídas, devoluções e ajustes de inventário, com histórico
- Alertas de estoque baixo e crítico
- Dashboard de indicadores
- **Login com perfis** (administrador e operador)
- **Previsão de demanda e ponto de pedido**: quando comprar, quanto comprar e quando o produto acaba
- **Pedidos de compra**: gerados a partir das sugestões, um por fornecedor; ao receber, as entradas são lançadas no estoque
- **Relatórios de gestão**: curva ABC, giro e cobertura por categoria, estoque parado — com exportação em Excel e PDF
- Assistente Smart AI que entende linguagem natural, lembra o assunto da conversa e executa ações (veja abaixo)
- **Auditoria** de todas as alterações (quem, quando, de onde, antes → depois), com tela de consulta e exportação em CSV
- **Segurança e LGPD** (veja a seção própria)
- **Busca global** (`Ctrl + K` ou `/`) e **central de notificações** (sininho no menu)
- **Importação e exportação de produtos** em Excel/CSV, com prévia e relatório de erros (nada é gravado se houver erro)
- **Painel do fornecedor** com entregas no prazo e prazo real de entrega
- **Fotos dos produtos**: na lista, no detalhe, no cadastro e na busca; o servidor corrige a rotação, tira os metadados (GPS) e gera foto e miniatura em WebP
- **Para hoje** no topo do dashboard: o que comprar, quanto dinheiro está parado e quais entregas atrasaram
- **Tabelas** com ordenação por coluna (fica salva), cabeçalho fixo e telas vazias que dizem o que fazer
- **Celular**: menu inferior, tabelas em cartões, filtros recolhidos, modais que sobem de baixo
- **Tour de primeiro acesso** (4 passos) e acessibilidade: foco visível, "pular para o conteúdo", movimento reduzido

## Perfis de acesso

| | Administrador | Operador |
| --- | --- | --- |
| Ver telas, relatórios e exportações | ✓ | ✓ |
| Registrar movimentações | ✓ | ✓ |
| Receber pedidos de compra | ✓ | ✓ |
| Cadastrar/editar/excluir produtos e fornecedores | ✓ | |
| Gerar, enviar e cancelar pedidos | ✓ | |
| Criar usuários | ✓ | |

Usuários de demonstração: `admin@smartstock.com` e `operador@smartstock.com`, ambos com senha `123456` (troque em **Minha conta**, clicando no seu nome no topo). O responsável de cada movimentação é sempre o usuário logado.

## Como a previsão funciona

- **Demanda diária:** média das saídas dos últimos 90 dias.
- **Estoque de segurança:** 1,65 × desvio-padrão diário × √prazo do fornecedor (95% de nível de serviço).
- **Ponto de pedido:** demanda × prazo + estoque de segurança. Abaixo dele, a situação é *comprar agora*; até 7 dias de folga, *comprar em breve*.
- **Quantidade sugerida:** até o estoque máximo, descontando o que já está em pedidos abertos.
- **Saídas fora do padrão:** saídas dos últimos 30 dias com z-score robusto (mediana/MAD) ≥ 3,5.

# Como rodar

**Dê dois cliques em `INICIAR.bat`** (na pasta do projeto). Na primeira vez ele prepara o Python, instala as bibliotecas e cria o `ai/.env` com uma `SECRET_KEY` nova (1 ou 2 minutos); depois só liga o sistema e abre **http://127.0.0.1:5000** no navegador. Para desligar, feche a janela preta.

Entre com `admin@smartstock.com` / `123456`.

- No VS Code: `Ctrl + Shift + B` faz o mesmo.
- Mac/Linux: `./iniciar.sh`.
- Precisa só do [Python 3.11+](https://www.python.org/downloads/) instalado (com "Add python.exe to PATH" marcado).

<details>
<summary>Passo a passo manual</summary>

```bash
cd ai
python -m venv venv
venv\Scripts\activate          # Windows  (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # Windows  (Mac/Linux: cp .env.example .env) — preencha a SECRET_KEY
python server.py
```

</details>

O Live Server (**Go Live**) continua funcionando: com o `python server.py` rodando, as telas usam o banco normalmente. Sem o servidor, elas mostram uma cópia do banco (`Frontend/data/base.js`) só para leitura, com um aviso no topo.

Os gráficos usam Chart.js pela internet (jsDelivr), então é preciso estar conectado. As telas de Compras, Relatórios e Minha conta precisam do servidor ligado.

Para que os logins continuem válidos depois de reiniciar o servidor, coloque uma `SECRET_KEY` no `.env` (o `.env.example` mostra como gerar).

# Produção com Docker (PostgreSQL, monitoramento e backup)

```bash
cp ai/.env.example ai/.env     # preencha SECRET_KEY (32+ caracteres), POSTGRES_PASSWORD e GRAFANA_SENHA
docker compose --env-file ai/.env up -d --build
```

| Endereço | O que é |
| --- | --- |
| http://localhost:8080 | Sistema (gateway Nginx → Python, Java e C#) |
| http://localhost:8080/api/docs | Swagger da API Python |
| http://localhost:3000 | Grafana com o painel "Smart Stock Manager" (usuário `admin`) |
| http://localhost:9090 | Prometheus |

Containers: `postgres`, `python-ai`, `compras-java`, `cadastros-dotnet`, `gateway`, `backup` (pg_dump diário em `./backups`, guarda 14), `prometheus` e `grafana`. O banco fica no volume `postgres`. Para um Oracle local: `docker compose --profile oracle up -d oracle` (veja `services/compras-java/README.md`).

Restaurar um backup do PostgreSQL:

```bash
docker compose exec -T postgres pg_restore --clean --if-exists -U smartstock -d smartstock < backups/smart_stock-AAAAMMDD-HHMMSS.dump
```

Cada serviço também roda sozinho — instruções em `services/compras-java/README.md` e `services/cadastros-dotnet/README.md`. Para usar PostgreSQL fora do Docker, defina `DATABASE_URL=postgresql://usuario:senha@servidor:5432/banco` no `ai/.env` e instale o driver: `pip install "psycopg[binary]"`.

# Segurança e conformidade

| Item | Como funciona |
| --- | --- |
| Senhas | Guardadas só como hash. Mínimo de 8 caracteres com letras e números, sem o nome/e-mail e fora da lista de senhas óbvias |
| Primeiro acesso | Usuários iniciais e senhas temporárias exigem troca antes de usar o sistema |
| Força bruta | 5 tentativas erradas bloqueiam o usuário por 15 minutos; limite de tentativas por IP no login e no "esqueci minha senha" |
| Esqueci minha senha | Link por e-mail (SMTP no `.env`), vale 1 hora e uma única vez; a resposta não revela se o e-mail existe |
| Sessões | JWT de 12 horas. Trocar a senha, mudar o perfil ou desativar o usuário derruba as sessões abertas; "Sair de todos os outros dispositivos" em Minha conta |
| Usuários | Administrador cria, desativa, muda perfil e gera senha temporária; sempre sobra pelo menos um administrador |
| Auditoria | Login, falhas, bloqueios, cadastros, edições (antes → depois), movimentações, pedidos, usuários e backups — nos três serviços. Tela **Auditoria** com filtros e CSV |
| Cabeçalhos HTTP | Content-Security-Policy, X-Frame-Options, Referrer-Policy, HSTS (em HTTPS), `no-store` nas respostas da API |
| Conversas com a IA | Cada usuário vê só as próprias |
| LGPD | Página de privacidade, **exportação dos próprios dados** (Minha conta), **anonimização** de ex-colaboradores e retenção configurável da auditoria (`AUDITORIA_RETENCAO_DIAS`) |
| Backup | SQLite: cópia diária automática em `ai/backups` (e botão em Minha conta). PostgreSQL: container `backup` com pg_dump diário |
| Monitoramento | `/metrics` (Python e C#) e `/actuator/prometheus` (Java), bloqueados no gateway; protegíveis com `METRICS_TOKEN`; logs em JSON com id da requisição (`LOG_FORMATO=json`) |

# Integração contínua

A cada push ou pull request na `main`, o GitHub Actions (`.github/workflows/ci.yml`) roda seis jobs:

1. **Python** — pytest no SQLite, com relatório de **cobertura**
2. **Python + PostgreSQL** — a mesma suíte num PostgreSQL 16 real
3. **E2E** — Playwright abre um navegador de verdade e faz os fluxos principais (login, busca, movimentação, compra completa, planilha, permissões, Smart AI)
4. **Java** — `mvn test` (JUnit + MockMvc)
5. **C#** — `dotnet test` (xUnit com a base real de 150 produtos)
6. **Integração** — sobe tudo com Docker Compose e testa pelo gateway: login, produtos no C#, sugestões no Java, chat, auditoria, Swagger, bloqueio do `/metrics` e coleta do Prometheus

# Banco de dados

O mesmo código roda em dois bancos:

- **SQLite** (padrão, `ai/data/smart_stock.db`) — o `INICIAR.bat` usa este, sem instalar nada.
- **PostgreSQL** (produção) — basta definir `DATABASE_URL`. O Docker Compose já sobe um PostgreSQL 16.

A estrutura é criada por **migrations versionadas** (`ai/app/database/migracoes.py`), registradas na tabela `schema_migrations`, no estilo do Flyway: cada mudança de estrutura é uma migration nova, aplicada uma vez só. Bancos criados antes das migrations são reconhecidos (baseline) sem perder dados.

| Migration | O que cria |
| --- | --- |
| 001 | Estrutura original + carga de 15 fornecedores, 150 produtos e 1.000 movimentações (`ai/data/smart_stock_manager_1000.sql`) |
| 002 | Usuários e pedidos de compra |
| 003 | Auditoria, segurança do login (bloqueio, troca obrigatória, versão da sessão) e conversas da IA |

Comandos:

- `python server.py --reset-db` recria o banco do zero.
- `python server.py --backup` faz um backup agora.
- `python server.py --exportar-copia` atualiza a cópia usada sem servidor.

Regras aplicadas pela API:

| Regra | Como funciona |
| --- | --- |
| Status | **Normal** acima do mínimo; **Estoque baixo** até o mínimo; **Crítico** até 35% do mínimo (as mesmas regras das views) |
| Sugestão de compra | Quantidade para chegar ao estoque máximo |
| Saídas | Recusadas se passarem do estoque disponível |
| Entradas | Recusadas se passarem do estoque máximo |
| Valores | Entradas e uso interno pelo custo; vendas e devoluções pelo preço de venda |
| Editar o estoque de um produto | Gera um "Ajuste (Inventário)" com a diferença, para o histórico fechar |
| Excluir produto | Só é permitido se ele não tiver movimentações |

Observação sobre os dados: em 79 dos 150 produtos, a soma das movimentações não fecha com o estoque atual (o SKU-1002, por exemplo, soma +126 no histórico e tem 33 em estoque). Por isso o dashboard mostra a movimentação mensal de cada produto, e não uma reconstrução do estoque mês a mês.

# Smart AI (assistente com IA)

O assistente fica no botão **✦ Smart AI** (ou `Ctrl + J`) em todas as telas e responde com os dados do banco.

**O que ele entende**

- Escrita do dia a dia, com erros de digitação e abreviações: "qnto tem do notbook pro?"
- Produtos por parte do nome ou SKU — "mouse" traz as três variações; "e o pro?" escolhe a certa
- Fornecedores ("da Nexus", "megapak"), categorias ("eletrônicos", "EPIs") e pedidos ("PC-0001")
- Períodos: hoje, ontem, esta semana, semana passada, mês passado, "em outubro", "últimos 15 dias"
- **Continuação do assunto**: depois de falar de um produto, "fornecedor dele", "histórico dele" e "quando ele acaba?" funcionam; "e em ferramentas?" repete a pergunta anterior para outra categoria
- **Tela atual**: na página de um produto, "quando devo comprar ele?" já sabe qual é

**O que ele responde**

| Assunto | Exemplos |
| --- | --- |
| Estoque | "quanto tenho de notebook?", "onde fica o SKU-1050?", "resumo do estoque" |
| Compras | "quando devo comprar?", "o que comprar da Nexus?", "o que preciso repor?" |
| Previsão | "quando o mouse vai acabar?", "saídas fora do padrão" |
| Movimentações | "o que mais saiu no mês passado?", "entradas dos últimos 15 dias" (compara com o período anterior) |
| Gestão | "curva ABC", "estoque parado de eletrônicos", "giro por categoria", "valor do estoque" |
| Pedidos e fornecedores | "pedidos em andamento", "PC-0001", "telefone da MegaPack" |
| Conceitos | "o que é ponto de pedido?", "explique a curva ABC" |

As respostas vêm com tabelas, **sugestões de próxima pergunta** e **botões de ação** (abrir a tela certa, baixar PDF/Excel, gerar pedido de compra com confirmação — só para administradores). Ao abrir, ele dá um resumo do que está urgente, e o botão mostra quantos produtos precisam de compra. Dá para ditar a pergunta pelo microfone (Chrome e Edge).

**Dois modos**

- **Local (padrão, gratuito):** motor próprio em Python (`ai/app/core/smart_ai.py` + `nlp.py`), sem internet.
- **OpenAI:** com `USAR_IA=true` e uma chave no `.env`, o modelo (`gpt-4.1-mini` por padrão) responde usando **function calling**: ele mesmo consulta o banco pelas 13 ferramentas de `ai/app/core/ai_tools.py`, lembra das últimas mensagens da conversa e nunca recebe o banco inteiro. Sugestões e botões continuam vindo do motor local. Se a OpenAI falhar, a resposta sai do modo local.

## API

| Método | Rota | O que faz |
| --- | --- | --- |
| GET | `/api/status` | Se o servidor está online e qual modo da IA está ativo |
| GET | `/api/dados` | Produtos, fornecedores, movimentações e KPIs numa chamada |
| GET / POST | `/api/produtos` | Lista ou cadastra produtos |
| GET / PUT / DELETE | `/api/produtos/<sku>` | Detalhe (com histórico), edição ou exclusão |
| GET / POST | `/api/movimentacoes` | Lista (`?sku=`, `?limite=`) ou registra movimentações |
| GET / POST | `/api/fornecedores` | Lista ou cadastra fornecedores |
| GET | `/api/kpis` | View `vw_dashboard_kpis` |
| GET | `/api/alertas` | View `vw_alertas_estoque` |
| POST | `/api/chat` | `{mensagem, conversa_id?, pagina?, sku?}` → `{resposta, modo, conversa_id, sugestoes, acoes, intencao}` |
| GET | `/api/assistente/boas-vindas` | Saudação com os alertas do dia (`?pagina=`, `?sku=`) |
| POST | `/api/logout` · `/api/me/encerrar-sessoes` | Sair · sair de todos os dispositivos |
| POST | `/api/senha/esqueci` · `/api/senha/redefinir` | Link por e-mail · nova senha com o link |
| GET | `/api/me/dados` | Exportação dos dados pessoais (LGPD) |
| PUT | `/api/usuarios/{id}` | Nome, perfil, ativar/desativar (admin) |
| POST | `/api/usuarios/{id}/redefinir-senha` · `/anonimizar` | Senha temporária · anonimização (admin) |
| GET | `/api/auditoria` · `/api/auditoria/exportar.csv` | Trilha de auditoria com filtros (admin) |
| GET · POST | `/api/admin/backups` | Listar e criar backups (admin) |
| GET | `/api/docs` · `/api/openapi.json` | Swagger UI e especificação OpenAPI |
| GET | `/metrics` | Métricas do Prometheus |
| GET | `/api/insights` | Até 3 insights para o dashboard |
| GET / DELETE | `/api/conversas/<id>` | Abre ou exclui uma conversa |
| POST | `/api/login` | `{email, senha}` → `{token, usuario}` |
| GET | `/api/me` | Usuário logado |
| POST | `/api/me/senha` | Troca a própria senha |
| GET / POST | `/api/usuarios` | Lista ou cria usuários (administrador) |
| GET | `/api/previsao` | Previsão por produto, resumo e saídas fora do padrão |
| GET | `/api/pedidos/sugestoes` | Sugestões de compra agrupadas por fornecedor |
| GET / POST | `/api/pedidos` | Lista ou cria pedidos de compra |
| POST | `/api/pedidos/gerar` | Gera pedidos a partir das sugestões (`{fornecedores?}`) |
| POST | `/api/pedidos/<id>/enviar\|receber\|cancelar` | Muda o status; receber lança as entradas |
| GET | `/api/pedidos/<id>/pdf` · `/xlsx` | Pedido em PDF ou Excel |
| GET | `/api/relatorios` | Curva ABC, giro/cobertura e estoque parado |
| GET | `/api/relatorios/exportar.xlsx` · `.pdf` | Relatório completo em Excel ou PDF |
| GET | `/api/busca?q=` | Busca global: produtos, fornecedores, pedidos, ações e telas |
| GET | `/api/notificacoes` | Avisos do momento (cada um com id estável) |
| GET | `/api/imagens/produtos` | `{sku: versão}` dos produtos com foto |
| GET | `/api/imagens/produtos/<sku>` | Foto em WebP (`?tam=mini` = miniatura 200 px). Sem login, para funcionar em `<img>`; com `?v=` fica em cache |
| PUT · DELETE | `/api/imagens/produtos/<sku>` | Envia/troca (multipart, campo `imagem`, até 8 MB) ou remove a foto (admin) |
| GET | `/api/painel/hoje` | Topo do dashboard: o que comprar até hoje, dinheiro parado e entregas atrasadas |
| GET | `/api/painel/fornecedores/<id>` | Painel do fornecedor: produtos, pedidos, prazo real, entregas no prazo |
| GET | `/api/planilhas/produtos.xlsx` · `/api/planilhas/produtos/modelo.xlsx` | Catálogo em Excel · planilha modelo |
| POST | `/api/planilhas/produtos` | Importa `.xlsx`/`.csv` (campo `arquivo`); sem `?confirmar=1` só mostra a prévia (admin) |

Todas as rotas, exceto `/api/status` e `/api/login`, pedem o cabeçalho `Authorization: Bearer <token>`.

Testes: `cd ai` e `python -m pytest` · ponta a ponta: `python -m pytest e2e` (veja [Docs/desenvolvimento.md](Docs/desenvolvimento.md)).

# Design system

O visual das telas fica em `Frontend/css/layout.css` (menu lateral, cabeçalhos, tabelas, botões e campos) e as cores dos temas claro e escuro em `Frontend/css/shell.css`.

A interface usa o design system do projeto, com tema claro e escuro (botão ☾ / ☀ no topo):

- `Frontend/css/tokens.css` — cores, tipografia, espaçamentos, raios e sombras
- `Frontend/css/bundle.css` — componentes (botões, badges, cards, tabelas, modais, formulários)
- `Frontend/css/app.css` — estrutura das telas
- `Frontend/css/dashboard.css` — layout do dashboard
- `design-system/index.html` — documentação completa (abra com o Live Server em `/design-system/`)

# Próximos passos

- **Fase B — operação:** entrada por XML da NF-e, vários depósitos, lotes e validade, custo médio, aprovação de pedidos por valor e alertas por e-mail
- **Fase C — experiência e nuvem:** telas em React + TypeScript, inventário pelo celular com código de barras, deploy na Azure com Terraform e exportação para Power BI

# Contribuindo

Veja [CONTRIBUTING.md](CONTRIBUTING.md). Vulnerabilidades: [SECURITY.md](SECURITY.md). Histórico de versões: [CHANGELOG.md](CHANGELOG.md).

# Autora

**Thais Nathalia Venancio Mainardes** — Software Engineer · Full Stack & Data/IA · [GitHub](https://github.com/Thais-Mainardes)

# Licença

[MIT](LICENSE)
