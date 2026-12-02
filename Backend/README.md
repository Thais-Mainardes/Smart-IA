# Backend do Smart Stock Manager

O backend hoje está dividido em microsserviços:

| Serviço | Linguagem | Pasta |
| --- | --- | --- |
| Login, IA, previsão de demanda, relatórios | Python + Flask | [`ai/`](../ai) |
| Pedidos de compra | Java 21 + Spring Boot | [`services/compras-java/`](../services/compras-java) |
| Produtos, fornecedores e movimentações | C# + ASP.NET Core 8 | [`services/cadastros-dotnet/`](../services/cadastros-dotnet) |

O gateway Nginx (`gateway/nginx.conf`) junta tudo numa porta só. Veja a seção **Arquitetura** do README principal.

> O arquivo `banco.sql` na raiz é o esquema original pensado para SQL Server. O banco usado hoje é o de
> `ai/data/smart_stock_manager_1000.sql` (SQLite) e, no serviço Java, `services/compras-java/db/oracle/schema.sql` (Oracle).
