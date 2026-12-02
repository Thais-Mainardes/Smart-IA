package br.com.smartstock.compras.pedidos;

import java.util.List;
import java.util.Map;

import br.com.smartstock.compras.comum.ErroDeNegocio;
import br.com.smartstock.compras.pedidos.Requisicoes.GerarPedidos;
import br.com.smartstock.compras.pedidos.Requisicoes.NovoPedido;
import br.com.smartstock.compras.seguranca.AutenticacaoInterceptor;
import br.com.smartstock.compras.seguranca.Usuario;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Mesmas rotas e mesmo JSON do serviço Python, para o gateway poder trocar um pelo outro.
 * PDF e Excel dos pedidos continuam no serviço Python.
 */
@RestController
public class PedidoController {

    private final PedidoService servico;

    public PedidoController(PedidoService servico) {
        this.servico = servico;
    }

    @GetMapping("/api/compras/saude")
    public Map<String, Object> saude() {
        return Map.of("online", true, "servico", "compras-java");
    }

    @GetMapping("/api/pedidos")
    public List<Pedido> listar() {
        return servico.listar();
    }

    @GetMapping("/api/pedidos/sugestoes")
    public List<Map<String, Object>> sugestoes(@RequestHeader("Authorization") String autorizacao) {
        return servico.sugestoes(autorizacao);
    }

    @GetMapping("/api/pedidos/{id}")
    public Pedido buscar(@PathVariable String id) {
        return servico.buscar(id);
    }

    @PostMapping("/api/pedidos")
    @ResponseStatus(HttpStatus.CREATED)
    public Pedido criar(@RequestBody NovoPedido corpo,
                        @RequestAttribute(AutenticacaoInterceptor.ATRIBUTO) Usuario usuario) {
        exigirAdmin(usuario);
        return servico.criar(corpo.idFornecedor(), corpo.itens(), usuario, corpo.observacao());
    }

    @PostMapping("/api/pedidos/gerar")
    @ResponseStatus(HttpStatus.CREATED)
    public List<Pedido> gerar(@RequestBody(required = false) GerarPedidos corpo,
                              @RequestHeader("Authorization") String autorizacao,
                              @RequestAttribute(AutenticacaoInterceptor.ATRIBUTO) Usuario usuario) {
        exigirAdmin(usuario);
        return servico.gerar(corpo == null ? null : corpo.fornecedores(), usuario, autorizacao);
    }

    @PostMapping("/api/pedidos/{id}/{acao}")
    public Pedido acao(@PathVariable String id, @PathVariable String acao,
                       @RequestAttribute(AutenticacaoInterceptor.ATRIBUTO) Usuario usuario) {
        // Operador pode receber; enviar e cancelar são do administrador.
        if (("enviar".equals(acao) || "cancelar".equals(acao)) && !usuario.admin()) {
            throw new ErroDeNegocio("Seu perfil não tem permissão para esta ação.", HttpStatus.FORBIDDEN);
        }
        return servico.mudarStatus(id, acao, usuario);
    }

    private static void exigirAdmin(Usuario usuario) {
        if (!usuario.admin()) {
            throw new ErroDeNegocio("Seu perfil não tem permissão para esta ação.", HttpStatus.FORBIDDEN);
        }
    }
}
