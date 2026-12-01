# Fase `realizar_pedido` (v3): consulta de peças e pedido no chatbot

Desenho aprovado no plano de 2026-11-28 (refatoração conceitual e fase `realizar_pedido`). A Parte A do plano, a renomeação para `catalogo_pecas` e `chatbot_vendas`, já está na `main`.

## Intenção

Depois de "Veículo encontrado com sucesso" (M10), o chatbot deixa de responder a M11 ("consulta ainda não disponível"). Em vez disso:
1. busca na API as peças do veículo;
2. mostra as opções que correspondem à peça pedida;
3. pergunta a quantidade;
4. repete com "Deseja mais alguma peça para esse veículo?";
5. no fim, mostra o pedido para validação, **sem preço**, e grava o pedido confirmado em JSON para a equipe.

O orçamento (preço e total) é a fase seguinte, `preparar_orcamento` (v4), e fica fora daqui.

## Objetivos, não objetivos e antiobjetivos

- **Objetivos:**
  - pedido com uma ou mais peças, de um ou mais veículos;
  - escolha guiada por lista;
  - quantidade;
  - ajuste antes de confirmar;
  - JSON com evidências;
  - pendências no TXT.
- **Não objetivos:**
  - preço e total;
  - sinônimos;
  - estoque (P21: a base não tem esse dado);
  - mudanças na API (a rota `POST /v1/veiculos/pecas` já atende).
- **Antiobjetivos:**
  - escolher uma peça por suposição;
  - mostrar valor que não veio da API;
  - deixar a LLM escrever opções, quantidades ou textos;
  - gravar nome ou telefone no JSON.

## Decisões do usuário

1. **Lista e ciclo:**
   - lista das peças que mais se enquadram na descrição;
   - escolhida a peça, o chatbot pergunta a quantidade, se ela não veio junto;
   - ciclo com "Deseja mais alguma peça para esse veículo?".
2. **Várias peças de uma vez:** a quantidade é pedida para cada uma.
3. **Outro veículo:** volta à identificação do motor e mantém o carrinho.
4. **Fechamento:** lista para validação sem preço: "Item N, Veículo, Peça, Quantidade".
5. **Pares "número" × "`#NAC_`número":** uma linha por par; o JSON guarda os dois códigos (P4 aberta).
6. **Não confirmou:** o cliente ajusta (remove item ou muda a quantidade) e valida de novo.
7. **Busca:** uma chamada traz as peças do veículo, que o chatbot ordena.
8. **Pacotes:** `chatbot_vendas/realizar_pedido/` (e, no futuro, `realizar_pedido/preparar_orcamento/`).
9. **Tipo certo, aviso se aproximado:**
   - só entram peças cujo grupo corresponde ao tipo pedido;
   - se algum detalhe não casar, a lista vem como "opções mais próximas";
   - escolha direta só quando tudo casou.
10. **Combustível conflitante** (o mesmo motor com combustíveis diferentes na base): a busca usa todos os registros do motor.
11. **Estoque:** sem estoque, a peça é informada e não entra no pedido. Fica pendente (P21) até existir fonte autorizada.

## Abordagens consideradas

| Abordagem | Como | Trocas | Escolha |
|---|---|---|---|
| A. Filtro na API | `texto` e `grupo` da rota fazem o filtro | Exige mapear a fala para grupo e palavras exatas. "Bronzina de biela" sem biela daria lista vazia, sem "mais próximas". | não |
| B. LLM escolhe | a LLM recebe as peças e indica as candidatas | Contraria a regra "a LLM só interpreta" e não é determinística. | não |
| **C. Traz e ordena no chatbot** | uma chamada por veículo; a seleção é uma regra Python | Determinística, testável, e permite o aviso de aproximação. | **sim** (decisão 7) |

## Desenho

### Busca e seleção: `chatbot_vendas/realizar_pedido/busca_pecas.py` (sem LLM)

- **Aplicações da busca:** os `codigos_aplicacao` do candidato escolhido, depois da P17.
  - Um candidato só tem mais de um combustível quando a base tem conflito (`COMBUSTIVEL_CONFLITANTE`). Então usar todas as aplicações do candidato cumpre a decisão 10, e sem conflito todas já são do combustível escolhido.
  - **Combustível informado já no pedido** (escolha minha): a consulta de motorizações veio filtrada e esconde o conflito. Por isso, uma segunda consulta sem o filtro procura o mesmo `chave_motor`; se ele tiver mais de um combustível, a busca usa todas as aplicações dele. O alerta de conflito vai para o TXT.
- **Cache:** uma chamada `POST /v1/veiculos/pecas` por conjunto de aplicações na sessão. Toda resposta usada passa por `Pendencias.registrar_resposta`.
- **Palavras:**
  - normalizadas (`texto.normalizar`), separadas em palavras de letras e números (`0.25` e `+0,25` viram `0,25`) e no singular (`conferencia.singularizar`);
  - sem as palavras vazias DE, DA, DO, DAS, DOS, PARA, COM, O, A, OS, AS, UM, UMA, E, C, EM, NO, NA, JOGO e PECA. KIT não entra na lista, porque é a cabeça do grupo KIT DE DISTRIBUICAO.
  - A **cabeça** de um texto é a sua primeira palavra. "VALVULAS PARA MOTOR" vira [VALVULA, MOTOR], com a cabeça VALVULA.
- **Regra de seleção** (decisão 9; os detalhes são escolhas minhas):
  1. **Tipo:**
     - 3 quando a cabeça do pedido é a cabeça do grupo ("bronzina", "guia de válvula", "anéis");
     - 2 quando a cabeça do pedido é outra palavra do grupo ("pistão" em ANEIS DE PISTAO, "válvula" em SEDES DE VALVULA, "comando de válvulas" em EIXOS DE COMANDO);
     - 0 nos demais casos, e esses ficam fora.
     
     Ficam só os produtos com o maior tipo. A cabeça do pedido manda: em "comando de válvulas", VALVULAS PARA MOTOR fica fora, porque válvula ali é qualificador.
  2. **Detalhe:** quantas palavras do pedido aparecem na descrição. Ficam só os produtos com o maior detalhe.
  3. **Exato:** tipo 3 **e** todas as palavras do pedido aparecem no grupo ou na descrição.
  4. **Resultado:**
     - nenhum produto: M29;
     - exato com uma linha: escolha direta;
     - exato com várias linhas: M26;
     - não exato: M34, sempre com lista.
- **Pares:** os produtos se agrupam por (descrição normalizada, número sem `#NAC_`), na ordem da API.
  - Cada grupo é uma **opção**, com o texto `{descrição} ({número sem #NAC_})`.
  - O JSON guarda todos os produtos da opção.
- **Refino:** uma resposta em texto à lista ("biela std") aplica a contagem de detalhe às opções mostradas:
  - uma com o maior número de palavras casadas (pelo menos uma): escolhida;
  - várias, menos que antes: a lista se repete só com elas;
  - senão: a mensagem segue para a LLM e, sem pedido novo, conta como tentativa inválida.

Comportamento com a base real (testes de conversa):

| Pedido | Veículo | Resultado |
|---|---|---|
| bronzina | Sentra 2016 | M26 com 5 opções (10 produtos) |
| bronzina biela std | Sentra 2016 | escolha direta (55.386.007) |
| bronzina de biela | Frontier 2008, YD25ETI | M34 com as 3 de mancal |
| 2 bronzinas e 4 anéis | Frontier 2008, YD25ETI | M26 de bronzina, depois M26 de anel, com as quantidades do pedido |
| válvula | Livina 2013 | M26 com as 2 válvulas (o grupo GUIAS fica fora) |
| guia de válvula | Livina 2013 | M26 com as 4 guias |
| pistão | Livina 2013 | M34 com os 3 anéis de pistão |
| bronzina | Livina 2013 | M29 |
| válvula | Kicks 2018 | M34 com guias e sedes |
| bronzina | Kicks 2018 GASOLINA (no pedido) | as bronzinas do motor HR16DE de todos os combustíveis |

### Conversa: `chatbot_vendas/realizar_pedido/etapas.py` (estados do pedido) e `fluxo.py`

- **A M10 inicia o pedido daquele veículo.**
  - As peças pedidas formam uma fila. Para cada uma: M29 (e segue a próxima), escolha direta, M26 ou M34.
  - Com a fila vazia, vem a M28.
  - "E o pistão?" refaz a fila no mesmo veículo, sem nova identificação.
- **Respostas resolvidas pelo código, sem LLM:**
  - número da lista;
  - refino em texto;
  - quantidade: 1 a 999, ou por extenso de "um/uma" a "dez", com "unidade(s)", "peça(s)" ou "jogo(s)" opcionais;
  - "sim" e "não";
  - "tirar o N" e "item N: Q".
- **Quando a LLM entra:**
  - **Pedido novo** (peça ou veículo):
    - em ESCOLHA_PECA e QUANTIDADE, a peça atual e o resto da fila saem, com pendência;
    - em todos os estados do pedido, a mensagem segue como no estado LIVRE, e o carrinho fica.
  - **Pergunta aceitável:** é respondida, e a pergunta pendente se repete sem contar tentativa.
  - **O resto** conta como tentativa inválida.
- **Estados** (3 tentativas inválidas seguidas encerram a etapa):

| Estado | Mensagem | Resposta válida | Inválida | Na 3ª inválida |
|---|---|---|---|---|
| `ESCOLHA_PECA` | M26 ou M34 | número, refino ou negativa (M37) | repete a lista | M37 e segue a fila |
| `QUANTIDADE` | M27 | 1 a 999 (M39) ou negativa (M37) | M33 | M37 e segue a fila |
| `MAIS_PECAS` | M28, ou M35 depois de um veículo sem M10 | peça (mesmo veículo), outro veículo, "sim" (M6 da peça) ou negativa | repete | fecha o veículo |
| `VALIDACAO` | M30 | "sim" (M31 e JSON), "não" (M32) ou comando de ajuste | repete M30 | M38; o carrinho fica |
| `AJUSTE` | M32 | comando de ajuste (volta à M30), ou "pronto" ou negativa (M30) | repete M32 | M30 |

- **Fechar o veículo** (negativa na M28 ou 3ª inválida):
  - com veículos na fila da M18: M19 e o próximo;
  - senão, com o carrinho cheio: M30;
  - senão: M36.
- **Veículo que termina sem M10** (M7, M20 ou M24) com o carrinho cheio e sem fila: vem a M35, em `MAIS_PECAS` (decisão minha). Sem fila e com o carrinho vazio, nada muda.
- **Carrinho:**
  - cada inclusão é uma linha nova (escolha minha: não soma linhas iguais, para manter o limite de 1 a 999 por linha);
  - um ajuste que esvazia o carrinho leva à M36;
  - o carrinho confirmado é gravado e zerado.
- **Interpretação:**
  - `VeiculoPedido.pecas` e `Interpretacao.pecas_gerais` passam a ser `list[PecaPedida]`, com `nome: str` e `quantidade: str | None`;
  - a quantidade só vale se aparecer no texto do usuário (conferência) e estiver entre 1 e 999.
- **Cliente da API:**
  - o `Transporte` recebe um corpo opcional: com corpo é POST em JSON, sem corpo é GET;
  - `ClienteApi.pecas(codigos)` chama `POST /v1/veiculos/pecas`;
  - o chatbot continua sem importar `sqlite3` nem `catalogo_pecas`.

### Mensagens novas (catálogo da skill e teste do catálogo)

| Id | Quando | Texto |
|---|---|---|
| M26 | opções exatas | `Encontrei estas opções de {peça} para o seu veículo. Qual delas você deseja?` + lista |
| M27 | peça escolhida sem quantidade | `Qual a quantidade de {peça escolhida}?` |
| M28 | fim da fila de peças | `Deseja mais alguma peça para esse veículo?` |
| M29 | nenhuma peça do tipo | `Não encontramos {peça} para {dados do veículo}.` |
| M30 | validação | `Confira o seu pedido:\n{itens}\nConfirma o pedido?`, uma linha `Item {n}, {veículo}, {peça}, quantidade {quantidade}` por item |
| M31 | pedido confirmado | `Pedido registrado com sucesso. Posso ajudar em algo mais?` |
| M32 | o cliente não confirmou | `Informe o item a remover ou a nova quantidade (ex.: "tirar o 2" ou "item 1: 4").` |
| M33 | quantidade inválida | `A quantidade precisa ser um número inteiro de 1 a 999. Qual a quantidade de {peça escolhida}?` |
| M34 | só opções aproximadas | `Não encontrei exatamente {peça} para o seu veículo. Estas são as opções mais próximas. Alguma delas serve?` + lista |
| M35 | veículo sem M10, carrinho cheio | `Deseja mais alguma peça ou outro veículo? Se não, encerramos o pedido.` |
| M36 | fechamento com carrinho vazio | `Seu pedido está vazio. Posso ajudar em algo mais?` |
| M37 | peça recusada ou não escolhida | `A peça {peça} não entrou no pedido.` |
| M38 | 3ª inválida na validação | `O pedido não foi confirmado e continua em aberto. Posso ajudar em algo mais?` |
| M39 | item incluído | `Incluído no pedido: {peça escolhida}, quantidade {quantidade}.` |

- `{peça}` é o texto do usuário em minúsculas, como na M11.
- `{peça escolhida}` é o texto da opção.
- `{veículo}` é o `{dados do veículo}` da M10.
- A M11 fica no catálogo sem uso, para não mudar a numeração.

Mudanças nos textos em relação ao plano (escolhas minhas):
- **M32:** sem "pronto", porque cada ajuste volta direto à M30.
- **M37:** sem "Não consegui entender", porque serve também à recusa.
- **M38 e M39:** mensagens novas. A validação precisava de uma saída clara, e o cliente precisa ver o que entrou no pedido.

### Registro

- **JSON do pedido:** `saidas/chat/{nome do TXT sem .txt}_pedido_{k}.json`, gravado só na confirmação, em UTF-8 e com `ensure_ascii=False`. Contém:
  - `sessao`, `pedido` (k), `status: "confirmado"` e `confirmado_em`, com o relógio do registro;
  - por item:
    - `item`;
    - `veiculo`: descrição da M10, fabricante, modelo, ano, `chave_motor`, motorização, combustível, `codigos_aplicacao` e `motorizacoes_originais` com evidência;
    - `peca`: o texto pedido, a descrição, o número, os `codigos_produto` e os **produtos da API inteiros**, com cada valor rastreado (tabela, chave, coluna, original);
    - `quantidade` e `origem_quantidade: "usuário"`;
    - `alertas`: os alertas da resposta de peças ligados aos produtos do item (`PRECO_AUSENTE`, `POSSIVEL_PRODUTO_DUPLICADO`...);
    - `revisao_humana`.
  - **Sem nome nem telefone.**
- **TXT (pendências):**
  - `[REVISÃO]` para todo alerta de revisão das respostas de peças;
  - `[PEÇA NÃO ENCONTRADA] {peça}: {veículo}`;
  - `[AMBIGUIDADE]` com a escolha da opção;
  - `[INFORMATIVA]` para:
    - opções aproximadas;
    - peça que não entrou no pedido;
    - combustível conflitante;
    - pedido confirmado (o nome do JSON);
    - pedido não confirmado ao encerrar, com os itens.

## O que fica para o construtor

- Nomes internos e organização dos métodos.
- Os conjuntos exatos de respostas afirmativas e negativas, desde que cubram as do desenho.
- A forma dos testes, desde que cada cenário da tabela e cada linha da tabela de estados tenha teste.
