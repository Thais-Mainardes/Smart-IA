package br.com.smartstock.compras.comum;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/**
 * Datas no formato de cada banco.
 *
 * <p>No SQLite as datas são texto "AAAA-MM-DD HH:MM:SS" (o mesmo que o serviço Python grava);
 * no Oracle são TIMESTAMP. Para a API, sempre saem como texto.</p>
 */
@Component
public class Relogio {

    public static final DateTimeFormatter FORMATO = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss");

    private final boolean datasComoTexto;

    public Relogio(@Value("${smartstock.datas-como-texto:true}") boolean datasComoTexto) {
        this.datasComoTexto = datasComoTexto;
    }

    /** Valor para gravar "agora" no banco. */
    public Object agora() {
        LocalDateTime agora = LocalDateTime.now().withNano(0);
        return datasComoTexto ? agora.format(FORMATO) : Timestamp.valueOf(agora);
    }

    /** Lê uma coluna de data/hora como texto, qualquer que seja o banco. */
    public static String ler(ResultSet rs, String coluna) throws SQLException {
        Object valor = rs.getObject(coluna);
        if (valor == null) {
            return null;
        }
        if (valor instanceof String texto) {
            return texto;
        }
        // Oracle: TIMESTAMP (o driver pode devolver um tipo próprio em getObject)
        Timestamp ts = rs.getTimestamp(coluna);
        return ts == null ? null : ts.toLocalDateTime().format(FORMATO);
    }
}
