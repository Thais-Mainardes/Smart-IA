# Compras — Java 21 + Spring Boot 3

Microsserviço dos **pedidos de compra** do Smart Stock Manager.

- Ciclo do pedido: **Aberto → Enviado → Recebido** (ou **Cancelado**)
- **Sugestões de compra**: pede a previsão de demanda ao serviço Python (`GET /api/previsao`), agrupa por fornecedor e tira o que já está em pedido aberto
- **Receber** lança uma "Entrada (Compra)" por item no estoque e recalcula o status do produto
- Login: valida o **JWT** emitido pelo Python (HS256 com a mesma `SECRET_KEY`), implementado com `javax.crypto`
- Banco: o mesmo **SQLite** dos outros serviços, **PostgreSQL** (perfil `postgres`) ou **Oracle** (perfil `oracle`)
- **Auditoria** na mesma tabela dos outros serviços (`servico = 'java'`)
- **Swagger UI** em `/swagger-ui.html` e métricas para o Prometheus em `/actuator/prometheus`

## Rodar

```bash
cd services/compras-java
export SECRET_KEY="a-mesma-chave-do-servico-python-com-32+-caracteres"
export DB_PATH=../../ai/data/smart_stock.db      # padrão
export PREVISAO_URL=http://localhost:5000        # serviço Python
mvn spring-boot:run
```

Sobe em `http://localhost:8081`. Testes: `mvn test`.

### Com PostgreSQL

```bash
SPRING_PROFILES_ACTIVE=postgres POSTGRES_HOST=localhost POSTGRES_DB=smartstock \
POSTGRES_USER=smartstock POSTGRES_PASSWORD=*** mvn spring-boot:run
```

As tabelas são criadas pelas migrations do serviço Python (rode-o uma vez apontando para o mesmo banco).

### Com Oracle

```bash
# 1. Suba um Oracle Database Free (na raiz do projeto)
docker compose --profile oracle up -d oracle

# 2. Crie as tabelas com o usuário da aplicação
sqlplus smartstock/smartstock@localhost:1521/FREEPDB1 @services/compras-java/db/oracle/schema.sql

# 3. Rode com o perfil oracle
SPRING_PROFILES_ACTIVE=oracle ORACLE_HOST=localhost ORACLE_SERVICE=FREEPDB1 \
ORACLE_USER=smartstock ORACLE_PASSWORD=*** mvn spring-boot:run
```

O SQL do repositório é portátil (sem `LIMIT`, sem `AS` em apelido de tabela, códigos com `MAX`), e as datas
viram `TIMESTAMP` no Oracle e texto no SQLite (`Relogio`).

## Rotas

| Método | Rota | Quem |
| --- | --- | --- |
| GET | `/api/pedidos` | todos |
| GET | `/api/pedidos/{id}` | todos |
| GET | `/api/pedidos/sugestoes` | todos |
| POST | `/api/pedidos` | admin |
| POST | `/api/pedidos/gerar` | admin |
| POST | `/api/pedidos/{id}/enviar` · `/cancelar` | admin |
| POST | `/api/pedidos/{id}/receber` | todos |
| GET | `/api/compras/saude` | sem login |

O JSON é o mesmo do serviço Python (snake_case), então o gateway pode encaminhar essas rotas para cá sem mudar nada no front.

## Estrutura

```
src/main/java/br/com/smartstock/compras/
├── ComprasApplication.java
├── comum/        ErroDeNegocio, TratadorDeErros, Relogio
├── seguranca/    Jwt, AutenticacaoInterceptor, WebConfig, Usuario
└── pedidos/      PedidoController, PedidoService, PedidoRepository,
                  EstoqueRepository, PrevisaoClient
```
