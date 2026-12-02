package br.com.smartstock.compras;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * Microsserviço de compras do Smart Stock Manager.
 *
 * <p>Cuida do ciclo dos pedidos de compra (Aberto → Enviado → Recebido / Cancelado).
 * As sugestões de compra vêm da previsão de demanda do serviço Python; ao receber
 * um pedido, as entradas são lançadas no estoque compartilhado.</p>
 */
@SpringBootApplication
public class ComprasApplication {

    public static void main(String[] args) {
        SpringApplication.run(ComprasApplication.class, args);
    }
}
