package br.com.smartstock.compras.seguranca;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Map;

import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.web.servlet.HandlerInterceptor;

/** Exige "Authorization: Bearer &lt;jwt&gt;" e deixa o usuário no atributo "usuario" da requisição. */
public class AutenticacaoInterceptor implements HandlerInterceptor {

    public static final String ATRIBUTO = "usuario";

    private final Jwt jwt;
    private final ObjectMapper json;

    public AutenticacaoInterceptor(Jwt jwt, ObjectMapper json) {
        this.jwt = jwt;
        this.json = json;
    }

    @Override
    public boolean preHandle(HttpServletRequest requisicao, HttpServletResponse resposta, Object handler) throws IOException {
        if (HttpMethod.OPTIONS.matches(requisicao.getMethod())) {
            return true;
        }

        String cabecalho = requisicao.getHeader("Authorization");
        if (cabecalho == null || !cabecalho.startsWith("Bearer ")) {
            return negar(resposta, "Entre no sistema para continuar.");
        }

        try {
            requisicao.setAttribute(ATRIBUTO, jwt.validar(cabecalho.substring(7)));
            return true;
        } catch (Jwt.TokenInvalido erro) {
            return negar(resposta, erro.getMessage());
        }
    }

    private boolean negar(HttpServletResponse resposta, String mensagem) throws IOException {
        resposta.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
        resposta.setContentType(MediaType.APPLICATION_JSON_VALUE);
        resposta.setCharacterEncoding(StandardCharsets.UTF_8.name());
        json.writeValue(resposta.getOutputStream(), Map.of("erro", mensagem));
        return false;
    }
}
