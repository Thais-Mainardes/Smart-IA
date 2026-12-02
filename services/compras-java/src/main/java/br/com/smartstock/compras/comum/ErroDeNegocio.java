package br.com.smartstock.compras.comum;

import org.springframework.http.HttpStatus;

/** Regra de negócio violada. Vira {"erro": "..."} com o status informado. */
public class ErroDeNegocio extends RuntimeException {

    private final HttpStatus status;

    public ErroDeNegocio(String mensagem) {
        this(mensagem, HttpStatus.BAD_REQUEST);
    }

    public ErroDeNegocio(String mensagem, HttpStatus status) {
        super(mensagem);
        this.status = status;
    }

    public HttpStatus getStatus() {
        return status;
    }
}
