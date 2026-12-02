package br.com.smartstock.compras.seguranca;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.Base64;
import java.util.Map;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;

/**
 * Valida o JWT emitido pelo serviço Python no login (HS256 + SECRET_KEY compartilhada).
 *
 * <p>Implementado só com a biblioteca padrão do Java (javax.crypto) para ficar claro
 * o que é verificado: assinatura, algoritmo, emissor e validade.</p>
 */
public class Jwt {

    public static final String EMISSOR = "smart-stock";
    private static final TypeReference<Map<String, Object>> MAPA = new TypeReference<>() { };

    private final byte[] chave;
    private final ObjectMapper json;
    private final Clock relogio;

    public Jwt(String segredo, ObjectMapper json, Clock relogio) {
        if (segredo == null || segredo.getBytes(StandardCharsets.UTF_8).length < 32) {
            throw new IllegalStateException("Defina SECRET_KEY com pelo menos 32 caracteres (a mesma do serviço Python).");
        }
        this.chave = segredo.getBytes(StandardCharsets.UTF_8);
        this.json = json;
        this.relogio = relogio;
    }

    /** Devolve o usuário do token ou lança {@link TokenInvalido}. */
    public Usuario validar(String token) {
        String[] partes = token == null ? new String[0] : token.split("\\.");
        if (partes.length != 3) {
            throw new TokenInvalido("Sessão inválida. Entre de novo.");
        }

        Map<String, Object> cabecalho = decodificar(partes[0]);
        if (!"HS256".equals(cabecalho.get("alg"))) {
            throw new TokenInvalido("Sessão inválida. Entre de novo.");
        }

        byte[] esperada = assinar(partes[0] + "." + partes[1]);
        byte[] recebida;
        try {
            recebida = Base64.getUrlDecoder().decode(partes[2]);
        } catch (IllegalArgumentException erro) {
            throw new TokenInvalido("Sessão inválida. Entre de novo.");
        }
        if (!MessageDigest.isEqual(esperada, recebida)) {
            throw new TokenInvalido("Sessão inválida. Entre de novo.");
        }

        Map<String, Object> dados = decodificar(partes[1]);
        if (!EMISSOR.equals(dados.get("iss"))) {
            throw new TokenInvalido("Sessão inválida. Entre de novo.");
        }
        Object exp = dados.get("exp");
        if (!(exp instanceof Number numero) || numero.longValue() <= relogio.instant().getEpochSecond()) {
            throw new TokenInvalido("Sua sessão expirou. Entre de novo.");
        }

        try {
            return new Usuario(
                    Long.parseLong(String.valueOf(dados.get("sub"))),
                    String.valueOf(dados.getOrDefault("nome", "")),
                    String.valueOf(dados.getOrDefault("email", "")),
                    String.valueOf(dados.getOrDefault("perfil", "")));
        } catch (NumberFormatException erro) {
            throw new TokenInvalido("Sessão inválida. Entre de novo.");
        }
    }

    /** Gera um token (usado nos testes, com a mesma estrutura do Python). */
    public String gerar(Usuario usuario, long validadeSegundos) {
        try {
            long agora = relogio.instant().getEpochSecond();
            String cabecalho = base64(json.writeValueAsBytes(Map.of("alg", "HS256", "typ", "JWT")));
            String corpo = base64(json.writeValueAsBytes(Map.of(
                    "sub", String.valueOf(usuario.id()), "nome", usuario.nome(), "email", usuario.email(),
                    "perfil", usuario.perfil(), "iss", EMISSOR, "iat", agora, "exp", agora + validadeSegundos)));
            return cabecalho + "." + corpo + "." + base64(assinar(cabecalho + "." + corpo));
        } catch (com.fasterxml.jackson.core.JsonProcessingException erro) {
            throw new IllegalStateException(erro);
        }
    }

    private Map<String, Object> decodificar(String parte) {
        try {
            return json.readValue(Base64.getUrlDecoder().decode(parte), MAPA);
        } catch (Exception erro) {
            throw new TokenInvalido("Sessão inválida. Entre de novo.");
        }
    }

    private byte[] assinar(String conteudo) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(chave, "HmacSHA256"));
            return mac.doFinal(conteudo.getBytes(StandardCharsets.US_ASCII));
        } catch (GeneralSecurityException erro) {
            throw new IllegalStateException(erro);
        }
    }

    private static String base64(byte[] bytes) {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }

    /** Token ausente, adulterado, de outro emissor ou vencido. */
    public static class TokenInvalido extends RuntimeException {
        public TokenInvalido(String mensagem) {
            super(mensagem);
        }
    }
}
