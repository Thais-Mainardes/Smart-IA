package br.com.smartstock.compras.seguranca;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class JwtTest {

    static final String CHAVE = "chave-de-teste-com-mais-de-32-caracteres";
    final Clock agora = Clock.fixed(Instant.parse("2026-11-30T12:00:00Z"), ZoneOffset.UTC);
    final Jwt jwt = new Jwt(CHAVE, new ObjectMapper(), agora);
    final Usuario admin = new Usuario(1, "Administrador", "admin@smartstock.com", "admin");

    @Test
    void aceitaTokenValido() {
        assertThat(jwt.validar(jwt.gerar(admin, 3600))).isEqualTo(admin);
    }

    @Test
    void aceitaTokenGeradoPeloPython() {
        // Gerado pelo serviço Python (PyJWT) com a mesma chave: jwt.encode({...}, CHAVE, algorithm="HS256")
        String doPython = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIyIiwibm9tZSI6Ik9wZXJhZG9yIGRlIEVzdG9xdWUiLCJlbWFpbCI6Im9wZXJhZG9yQHNtYXJ0c3RvY2suY29tIiwicGVyZmlsIjoib3BlcmFkb3IiLCJpc3MiOiJzbWFydC1zdG9jayIsImlhdCI6MTc2NDUwNDAwMCwiZXhwIjo0MTAyNDQ0ODAwfQ.yIGtNWEHSVC9xwO9-U3l2KAQ6qA_LDIzxYvDus1jH2U";
        Usuario usuario = jwt.validar(doPython);
        assertThat(usuario).isEqualTo(new Usuario(2, "Operador de Estoque", "operador@smartstock.com", "operador"));
        assertThat(usuario.admin()).isFalse();
    }

    @Test
    void recusaAssinaturaDeOutraChave() {
        String deOutraChave = new Jwt("outra-chave-tambem-com-mais-de-32-caracteres", new ObjectMapper(), agora).gerar(admin, 3600);
        assertThatThrownBy(() -> jwt.validar(deOutraChave)).isInstanceOf(Jwt.TokenInvalido.class);
    }

    @Test
    void recusaTokenVencido() {
        Jwt ontem = new Jwt(CHAVE, new ObjectMapper(), Clock.offset(agora, java.time.Duration.ofDays(-1)));
        assertThatThrownBy(() -> jwt.validar(ontem.gerar(admin, 3600)))
                .isInstanceOf(Jwt.TokenInvalido.class)
                .hasMessageContaining("expirou");
    }

    @Test
    void recusaLixoEChaveCurta() {
        assertThatThrownBy(() -> jwt.validar("abc.def")).isInstanceOf(Jwt.TokenInvalido.class);
        assertThatThrownBy(() -> new Jwt("curta", new ObjectMapper(), agora)).isInstanceOf(IllegalStateException.class);
    }
}
