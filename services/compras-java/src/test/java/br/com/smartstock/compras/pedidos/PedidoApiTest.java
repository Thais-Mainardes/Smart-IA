package br.com.smartstock.compras.pedidos;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.Map;

import br.com.smartstock.compras.seguranca.Jwt;
import br.com.smartstock.compras.seguranca.Usuario;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.core.io.ClassPathResource;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class PedidoApiTest {

    @TempDir
    static Path pasta;

    @DynamicPropertySource
    static void propriedades(DynamicPropertyRegistry registro) {
        registro.add("spring.datasource.url", () -> "jdbc:sqlite:" + pasta.resolve("teste.db"));
        registro.add("SECRET_KEY", () -> "chave-de-teste-com-mais-de-32-caracteres");
    }

    @Autowired
    MockMvc mvc;

    @Autowired
    JdbcClient jdbc;

    @Autowired
    Jwt jwt;

    @MockBean
    PrevisaoClient previsao;

    String admin;
    String operador;

    @BeforeEach
    void preparar() throws Exception {
        String script = new ClassPathResource("schema-teste.sql").getContentAsString(StandardCharsets.UTF_8);
        Arrays.stream(script.split(";\\s*\\n")).map(String::trim).filter(s -> !s.isEmpty())
                .forEach(sql -> jdbc.sql(sql).update());

        admin = "Bearer " + jwt.gerar(new Usuario(1, "Administrador", "admin@smartstock.com", "admin"), 3600);
        operador = "Bearer " + jwt.gerar(new Usuario(2, "Operador de Estoque", "operador@smartstock.com", "operador"), 3600);

        when(previsao.itens(anyString())).thenReturn(List.of(
                item("SKU-1001", "FOR-001", "Alpha Componentes", 98, 6370.0, "2026-11-28"),
                item("SKU-1002", "FOR-001", "Alpha Componentes", 65, 7800.0, "2026-12-05"),
                item("SKU-1003", "FOR-002", "Nexus Redes", 39, 17569.5, "2026-11-30"),
                item("SKU-9999", "FOR-002", "Nexus Redes", 0, 0.0, null)));
    }

    static Map<String, Object> item(String sku, String fornecedor, String nome, int qtd, double custo, String ate) {
        var mapa = new java.util.HashMap<String, Object>();
        mapa.put("sku", sku);
        mapa.put("id_fornecedor", fornecedor);
        mapa.put("fornecedor", nome);
        mapa.put("prazo_dias", 4);
        mapa.put("quantidade_sugerida", qtd);
        mapa.put("custo_sugerido_brl", custo);
        mapa.put("comprar_ate", ate);
        return mapa;
    }

    @Test
    void semTokenRecebe401() throws Exception {
        mvc.perform(get("/api/pedidos"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.erro").value("Entre no sistema para continuar."));
    }

    @Test
    void saudeNaoPedeLogin() throws Exception {
        mvc.perform(get("/api/compras/saude")).andExpect(status().isOk());
    }

    @Test
    void sugestoesAgrupamPorFornecedorEOrdenamPeloPrazo() throws Exception {
        mvc.perform(get("/api/pedidos/sugestoes").header("Authorization", admin))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(2))
                .andExpect(jsonPath("$[0].id_fornecedor").value("FOR-001"))
                .andExpect(jsonPath("$[0].itens.length()").value(2))
                .andExpect(jsonPath("$[0].total_brl").value(14170.0))
                .andExpect(jsonPath("$[0].comprar_ate").value("2026-11-28"))
                .andExpect(jsonPath("$[1].itens.length()").value(1));
    }

    @Test
    void operadorNaoGeraPedidos() throws Exception {
        mvc.perform(post("/api/pedidos/gerar").header("Authorization", operador)
                        .contentType(MediaType.APPLICATION_JSON).content("{}"))
                .andExpect(status().isForbidden());
    }

    @Test
    void cicloCompletoGerarEnviarReceber() throws Exception {
        mvc.perform(post("/api/pedidos/gerar").header("Authorization", admin)
                        .contentType(MediaType.APPLICATION_JSON).content("{\"fornecedores\": [\"FOR-002\"]}"))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$[0].id_pedido").value("PC-0001"))
                .andExpect(jsonPath("$[0].status").value("Aberto"))
                .andExpect(jsonPath("$[0].total_brl").value(17569.5))
                .andExpect(jsonPath("$[0].criado_por").value("Administrador"));

        // Já está em pedido aberto: sai das sugestões
        mvc.perform(get("/api/pedidos/sugestoes").header("Authorization", admin))
                .andExpect(jsonPath("$.length()").value(1));

        mvc.perform(post("/api/pedidos/PC-0001/enviar").header("Authorization", operador))
                .andExpect(status().isForbidden());
        mvc.perform(post("/api/pedidos/PC-0001/enviar").header("Authorization", admin))
                .andExpect(jsonPath("$.status").value("Enviado"));
        mvc.perform(post("/api/pedidos/PC-0001/receber").header("Authorization", operador))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("Recebido"))
                .andExpect(jsonPath("$.recebido_por").value("Operador de Estoque"));

        Map<String, Object> produto = jdbc.sql("SELECT estoque_atual, status_estoque FROM produtos WHERE sku = 'SKU-1003'")
                .query().singleRow();
        assertThat(((Number) produto.get("estoque_atual")).intValue()).isEqualTo(40);
        assertThat(produto.get("status_estoque")).isEqualTo("Verde (Normal)");

        Map<String, Object> entrada = jdbc.sql("SELECT * FROM movimentacoes WHERE documento_ref = 'PC-0001'").query().singleRow();
        assertThat(entrada.get("id_movimentacao")).isEqualTo("MOV-00010");
        assertThat(entrada.get("tipo_movimentacao")).isEqualTo("Entrada (Compra)");
        assertThat(((Number) entrada.get("valor_total_brl")).doubleValue()).isEqualTo(17569.5);
        assertThat(String.valueOf(entrada.get("data_hora"))).matches("\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}:\\d{2}");

        Map<String, Object> auditoria = jdbc.sql("SELECT COUNT(*) AS n, MIN(servico) AS servico FROM auditoria WHERE entidade = 'pedido' AND chave = 'PC-0001'")
                .query().singleRow();
        assertThat(((Number) auditoria.get("n")).intValue()).isEqualTo(3);  // criar, enviar, receber
        assertThat(auditoria.get("servico")).isEqualTo("java");

        mvc.perform(post("/api/pedidos/PC-0001/cancelar").header("Authorization", admin))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.erro").value("Este pedido já está recebido."));
    }

    @Test
    void pedidoSemItensValidosDa400() throws Exception {
        mvc.perform(post("/api/pedidos").header("Authorization", admin)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"id_fornecedor\": \"FOR-001\", \"itens\": [{\"sku\": \"SKU-1001\", \"quantidade\": 0}]}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.erro").value("O pedido precisa ter pelo menos um item com quantidade."));
    }

    @Test
    void pedidoInexistenteDa404() throws Exception {
        mvc.perform(get("/api/pedidos/PC-9999").header("Authorization", admin))
                .andExpect(status().isNotFound());
    }
}
