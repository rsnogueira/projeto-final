# Pedido em Markdown para os vendedores — desenho

Data: 2026-12-07. Fase `realizar_pedido` (v3). Plano aprovado pelo usuário na mesma data.

## Objetivo

Junto com o JSON do pedido confirmado, gravar uma versão legível do pedido para os vendedores revisarem, na mesma pasta e com o mesmo nome: `saidas/chat/ddmmaaaa_chat_{#}_pedido_{k}.md`.

## Decisões do usuário

- O MD traz o nome e o telefone do cliente. É uma exceção aberta **apenas** para o MD: o JSON continua sem dados pessoais. A guarda desses arquivos entra na pendência P18.
- O item que exige revisão humana ganha a linha `Revisão: {motivo}`.

## Formato

Segue o exemplo do usuário, com 3 espaços no fim das linhas (quebra de linha do Markdown):

```
## Pedido feito em 06/12/2026, às 20:14:20

### Cliente
 Nome: Gustavo Santos   
 Telefone: 21 985093467   

### Itens do Pedido
1. Veículo: **NISSAN FRONTIER, 2004**   
   motor: 4.07 TCA SPRINT 2.8 12V L4 SOHC, DIESEL   
   Item: ==CAMISAS DE CILINDRO MWM SPRINT C/ PARACHAMA+0.060"== (61.151.680)   
   Quantidade: 2 conjuntos de 2 peças   
   Valor do conjunto: R$ 109,89   
   Total: R$ 219,78   

### Total do pedido: R$ 219,78
```

- Título: a hora da confirmação (`confirmado_em` do JSON).
- Telefone: DDD, espaço e número (10 ou 11 dígitos, como a identificação valida); fora desse formato, como está; ausente, `(não informado)`, o mesmo para o nome.
- Veículo: `{fabricante} {modelo}, {ano}`; `motor: {motorização}, {combustível}`, com a parte ausente omitida e a linha inteira omitida quando faltam as duas.
- Quantidade: `3` (unidade) ou `2 conjuntos de 2 peças`; `Valor unitário` só com `QtdEmbalagem` = 1, senão `Valor do conjunto`.
- `Revisão: {mensagem} ({código}); …`: os alertas de severidade `revisao` do veículo e da peça, sem repetir, quando `revisao_humana` é verdadeiro.
- Com 10 itens ou mais, o recuo acompanha a largura do número.

## Implementação

- `chatbot_vendas/realizar_pedido/pedido_md.py`: `pedido_em_markdown(dados, nome, telefone)` monta o texto a partir do **mesmo dicionário** do JSON (`Carrinho.para_json`), para que os dois arquivos tenham os mesmos itens e totais. Determinístico, sem LLM.
- `EtapasPedido._confirmar`: monta os dois textos antes de gravar e abre os dois arquivos em modo `"x"`. Se um deles já existir, nenhum é gravado (o JSON recém-criado é apagado), a rodada volta atrás (M22) e a falha vai para as pendências. A pendência informativa cita os dois arquivos.

## Testes

- `tests/chatbot/test_pedido_md.py`: o exemplo do usuário reproduzido exatamente, item por unidade, linha de revisão, partes ausentes do veículo, 10 itens, nome e telefone ausentes, formato do telefone.
- `tests/chatbot/test_fluxo_pedido.py` (base real): a conversa grava o MD com o nome e o telefone da identificação e o mesmo total do JSON; MD existente não é sobrescrito e nada é gravado pela metade; o segundo pedido da sessão gera o segundo par de arquivos.
