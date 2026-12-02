package br.com.smartstock.compras.comum;

import java.util.Map;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.client.RestClientException;

/** Erros no mesmo formato dos outros serviços: {"erro": "mensagem"}. */
@RestControllerAdvice
public class TratadorDeErros {

    private static final Logger log = LoggerFactory.getLogger(TratadorDeErros.class);

    @ExceptionHandler(ErroDeNegocio.class)
    public ResponseEntity<Map<String, String>> negocio(ErroDeNegocio erro) {
        return ResponseEntity.status(erro.getStatus()).body(Map.of("erro", erro.getMessage()));
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<Map<String, String>> corpoInvalido(HttpMessageNotReadableException erro) {
        return ResponseEntity.badRequest().body(Map.of("erro", "Corpo da requisição inválido."));
    }

    @ExceptionHandler(RestClientException.class)
    public ResponseEntity<Map<String, String>> previsaoIndisponivel(RestClientException erro) {
        log.warn("Serviço de previsão indisponível: {}", erro.getMessage());
        return ResponseEntity.status(HttpStatus.BAD_GATEWAY)
                .body(Map.of("erro", "O serviço de previsão (Python) não respondeu. Tente de novo em instantes."));
    }
}
