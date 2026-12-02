# LoginCard

A tela de acesso: um card centralizado sobre o fundo da página com e-mail, senha e o botão Entrar.

## Anatomia
- `.login-page` centraliza `.login-container` (`login-max-width`, 400px) sobre `surface-page`.
- `.login-card` — `surface-card`, padding `space-35`, `radius-12`, `shadow-login`.
- h1 "Smart Stock Manager" em `page-title`, `.login-subtitle` "Acesse sua conta" em `text-secondary`.
- Dois FormFields e um botão primário de largura total.

## Boas práticas
- Use `autocomplete="email"` e `autocomplete="current-password"`.
- Erros de login aparecem como `.field-error` abaixo do formulário, sem revelar qual campo está errado.

## O consumidor fornece
O handler de envio e a mensagem de erro.
