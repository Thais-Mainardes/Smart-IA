package br.com.smartstock.compras.seguranca;

/** Usuário que veio no token. Perfis: "admin" ou "operador". */
public record Usuario(long id, String nome, String email, String perfil) {

    public boolean admin() {
        return "admin".equals(perfil);
    }
}
