package br.com.smartstock.compras.comum;

import java.util.Map;

import br.com.smartstock.compras.seguranca.Usuario;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Component;

/**
 * Grava na mesma tabela de auditoria dos outros serviços (coluna servico = 'java').
 * Roda dentro da transação de quem chama: se a operação falhar, o registro some junto.
 */
@Component
public class Auditoria {

    private final JdbcClient jdbc;
    private final Relogio relogio;
    private final ObjectMapper json;

    public Auditoria(JdbcClient jdbc, Relogio relogio, ObjectMapper json) {
        this.jdbc = jdbc;
        this.relogio = relogio;
        this.json = json;
    }

    public void registrar(Usuario usuario, String acao, String entidade, String chave,
                          Map<String, ?> antes, Map<String, ?> depois) {
        jdbc.sql("""
                        INSERT INTO auditoria (data_hora, id_usuario, usuario, acao, entidade, chave, antes, depois, servico)
                        VALUES (:agora, :idUsuario, :usuario, :acao, :entidade, :chave, :antes, :depois, 'java')
                        """)
                .param("agora", relogio.agora())
                .param("idUsuario", usuario == null ? null : usuario.id())
                .param("usuario", usuario == null ? null : usuario.nome())
                .param("acao", acao)
                .param("entidade", entidade)
                .param("chave", chave)
                .param("antes", paraJson(antes))
                .param("depois", paraJson(depois))
                .update();
    }

    private String paraJson(Map<String, ?> dados) {
        if (dados == null) {
            return null;
        }
        try {
            return json.writeValueAsString(dados);
        } catch (JsonProcessingException erro) {
            return null;
        }
    }
}
