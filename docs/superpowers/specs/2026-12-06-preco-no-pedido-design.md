# Preço no pedido (fase realizar_pedido)

Desenho aprovado pelo usuário em 2026-12-06. Antes, o pedido não mostrava preço, e preços e totais ficavam para a v4 (`preparar_orcamento`). Agora o chatbot mostra o preço de cada opção, o preço ao escolher a peça e, na validação, o total de cada item e o total do pedido.

## Decisões do usuário (2026-12-06)

1. **Moeda:** o `PRODUTO.PrecoProduto` está em reais (R$).
2. **Unidade (pendência P3 resolvida):** a `PRODUTO.QtdEmbalagem` diz como o produto é vendido.
   - `QtdEmbalagem` = 1: por unidade, e o preço é **unitário** (exemplo: pistão).
   - `QtdEmbalagem` > 1: em **conjunto indivisível** de `QtdEmbalagem` peças, e o preço é **do conjunto** (exemplo: camisas de cilindro em conjunto de 4). Só é correto dizer "unitário" com `QtdEmbalagem` = 1.
3. **Quantidade:** o pedido conta unidades de venda. "2" de um produto com `QtdEmbalagem` = 4 são 2 conjuntos (8 peças), e o total é 2 × o preço do conjunto. Não há fração de conjunto.
4. **Estoque:** a `QtdProduto` também conta unidades de venda (conjuntos). A conferência de estoque não muda.
5. **Opção sem preço confiável:** não entra no pedido, como a peça sem estoque (M44, com pendência de revisão).
6. **Onde aparece o preço:** na lista de opções (M26/M34), na escolha (M27 ou M45), na inclusão (M39) e na validação (M30).

## Preço confiável

Entre os códigos da linha que têm `PrecoProduto` na base (o par `#NAC_` com preço nulo fica de fora):
- todos com preço numérico positivo e iguais entre si;
- todos com `QtdEmbalagem` inteira ≥ 1 e iguais entre si.

Qualquer outro caso (preço não numérico, zerado ou negativo, par com preços ou embalagens diferentes, `QtdEmbalagem` ausente ou menor que 1) deixa a opção sem preço confiável. Na base de 2026-12-06, nenhuma das 52 peças com preço vinculadas a veículos cai nesse caso; o tratamento existe para não inventar valor se a base mudar.

## Mensagens

| Onde | Unidade (`QtdEmbalagem` = 1) | Conjunto (`QtdEmbalagem` > 1) |
|---|---|---|
| Lista (M26/M34) | `EIXO … (52.029.0311) — R$ 449,61 a unidade` | `GUIA … (11.785.080) — R$ 9,12 o conjunto de 24 peças` |
| Escolha | M27: `Qual a quantidade de {peça}? Preço unitário: R$ 449,61.` | M45: `Quantos conjuntos de {peça} você deseja? Cada conjunto tem 24 peças e custa R$ 9,12.` |
| Inclusão (M39) | `Incluído no pedido: {peça}, quantidade 2, R$ 449,61 cada, total R$ 899,22.` | `Incluído no pedido: {peça}, 2 conjuntos de 24 peças, R$ 9,12 o conjunto, total R$ 18,24.` |
| Item da M30 | `Item 1, {veículo}, {peça}, quantidade 2, valor unitário R$ 449,61, total R$ 899,22` | `Item 2, {veículo}, {peça}, 2 conjuntos de 24 peças, valor do conjunto R$ 9,12, total R$ 18,24` |
| Fim da M30 | `Total do pedido: R$ 917,46` e `Confirma o pedido?` | |
| Estoque (M40/M42) | `Temos 87 de …` | `Temos 87 conjuntos de …` |
| Sem preço confiável | lista: ` — preço indisponível`; escolhida: M44 `Não temos o preço de {peça} confirmado. A peça não entrou no pedido.` | |

Na escolha, a ordem das conferências é: preço (M44), estoque (M41/M40) e quantidade (M27/M45).

## Cálculo e JSON

- **Cálculo:** em `Decimal`, a partir do `preco.normalizado` da API (texto decimal exato). O total do item é o preço × a quantidade, e o total do pedido é a soma dos itens. O arredondamento aos centavos é só da exibição; os preços da base têm até 2 casas.
- **Item do JSON:** ganha `preco` com `moeda` (`BRL`), `unidade_venda` (`unidade` ou `conjunto`), `pecas_por_unidade_venda`, `valor_unidade_venda`, `total_item`, `codigo_produto` e as `evidencias` de `PrecoProduto` e `QtdEmbalagem`.
- **Pedido no JSON:** ganha `moeda` e `total_pedido`, e a observação "Sem preço" sai.
- **Teste:** `tests/chatbot/test_carrinho.py` recalcula os totais a partir dos itens.

## Código

- `chatbot_vendas/realizar_pedido/preco.py`: `preco_da_opcao` (a regra acima), `PrecoVenda` (valor, embalagem e textos), `reais` (formato `R$ 1.234,56`) e `descrever_quantidade`.
- `carrinho.py`: o `ItemPedido` ganha `preco`, e o carrinho ganha `total()`, as linhas da M30 e o JSON.
- `etapas.py`: monta a lista com o preço, escolhe entre M27 e M45, trata a M44 e mostra as quantidades em conjuntos nas mensagens de estoque.
- `mensagens.py`: as mensagens M27, M30 e M39 mudam, e entram as novas M44 e M45, mais `SEPARADOR_LISTA` e `SEM_PRECO`.

## Ponto para revisão humana

Pela regra decidida, a maioria das peças com preço é vendida em conjunto: só 2 das 52 peças com preço vinculadas a veículos têm `QtdEmbalagem` = 1, as duas eixos de comando. Alguns valores ficam baixos para um conjunto, por exemplo "R$ 9,12 o conjunto de 24 guias de válvula" e "R$ 47,74 o conjunto de 8 válvulas". O conhecimento do agente não é evidência, então o chatbot segue a regra do usuário. Mesmo assim, vale conferir uma amostra de preços com o cadastro de origem (pendência P23).
