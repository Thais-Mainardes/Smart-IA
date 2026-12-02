package br.com.smartstock.compras.pedidos;

import java.util.List;
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

/**
 * Busca a previsão de demanda no serviço Python (GET /api/previsao).
 * O token do usuário é repassado, então a mesma regra de acesso vale nos dois serviços.
 */
@Component
public class PrevisaoClient {

    private static final ParameterizedTypeReference<Map<String, Object>> MAPA = new ParameterizedTypeReference<>() { };

    private final RestClient http;

    public PrevisaoClient(RestClient.Builder builder, @Value("${smartstock.previsao-url:http://localhost:5000}") String url) {
        this.http = builder.baseUrl(url).build();
    }

    /** Itens da previsão (um por produto), com quantidade_sugerida, comprar_ate, custo_sugerido_brl etc. */
    @SuppressWarnings("unchecked")
    public List<Map<String, Object>> itens(String autorizacao) {
        Map<String, Object> resposta = http.get()
                .uri("/api/previsao")
                .header("Authorization", autorizacao)
                .retrieve()
                .body(MAPA);
        Object itens = resposta == null ? null : resposta.get("itens");
        return itens instanceof List<?> lista ? (List<Map<String, Object>>) lista : List.of();
    }
}
