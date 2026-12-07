# Registro da sessão (TXT do chatbot)

O chatbot da v2 grava cada sessão num arquivo TXT. O arquivo é gerado **pelo código** e nunca editado à mão. Ele fica em `saidas/`, que está no `.gitignore`, porque contém dados pessoais (nome e telefone). No uso direto pelo Claude Code não há TXT.

## Arquivo

- **Pasta:** `saidas/chat/`.
- **Nome:** `ddmmaaaa_chat_{#}.txt`.
  - A data é a do início da sessão.
  - O `{#}` é sequencial no dia e começa em 1: o próximo número é o maior já existente naquela data mais 1.
  - Exemplos: `20112026_chat_1.txt`, `20112026_chat_2.txt`.
- **Codificação:** UTF-8 com BOM, preservando acentos. Sem o BOM, o PowerShell 5.1 (`Get-Content`), o Excel e outros programas do Windows leem o arquivo como ANSI e trocam "Olá" por "OlÃ¡". Para ler em Python, use `encoding="utf-8-sig"`.
- **Conteúdo proibido:** a chave da LLM e qualquer outra credencial.

## Linhas da conversa

Cada mensagem, na ordem em que foi enviada, começa pela hora do envio e pelo autor:

```
[HH:MM:SS] Chatbot: <texto>
[HH:MM:SS] Usuário: <texto>
```

- A hora é a do momento do envio, no relógio local, com 24 horas.
- Mensagem com várias linhas, como as listas da M8 e da M9: a primeira linha leva o prefixo, e as seguintes são indentadas com dois espaços.
- O texto é gravado exatamente como foi enviado ou recebido.

## Seção de pendências

No fim da sessão, inclusive quando ela é interrompida, o código acrescenta a seção:

```
=== Pendências da sessão ===
[REVISÃO] <CÓDIGO_DO_ALERTA>: <mensagem> | <tabela> <chave> <coluna> = <valor original>
[REVISÃO] preço não confirmado para <peça escolhida> (código <n>: PrecoProduto <valor original>, QtdEmbalagem <valor original>): a peça não entrou no pedido
[AMBIGUIDADE] <o que era ambíguo>; escolha do usuário: <escolha> (ou: não resolvida)
[DADO AUSENTE] <dado> | <evidência>
[PEÇA NÃO ENCONTRADA] <peça>: <dados do veículo da M10>
[INFORMATIVA] <ex.: peças sem preço ocultadas na busca, com os códigos; veículo fora da base; opções aproximadas; combustível conflitante; peça que não entrou no pedido (sem estoque ou sem preço confirmado); pedido confirmado (o JSON) ou não confirmado ao encerrar, com os itens>
[FIPE] <divergência entre FIPE e base, se houver>
[FALHA] <falha técnica: chamada, código HTTP ou erro da LLM>
```

- No `[REVISÃO]` de `CORRESPONDENCIA_PARCIAL_MODELO` com a regra P17, liste as aplicações descartadas.

Sem nenhuma pendência, a seção traz uma única linha: `Nenhuma pendência.`.

## JSON do pedido (fase realizar_pedido)

Na confirmação (M31), o código grava `saidas/chat/{nome do TXT sem .txt}_pedido_{k}.json`, com um `k` por pedido confirmado na sessão. O arquivo é em UTF-8, nunca sobrescreve outro e **não tem nome nem telefone**. Ele contém:
- `sessao`, `pedido`, `status: "confirmado"` e `confirmado_em`;
- por item:
  - `veiculo`: a descrição da M10, `chave_motor`, combustível, `codigos_aplicacao`, `motorizacoes_originais` e `aplicacoes` (as linhas de APLICACAO da API, com evidência), os `alertas` do veículo (ex.: `COMBUSTIVEL_CONFLITANTE`) e a `origem` de cada campo (modelo e ano são os informados pelo usuário, normalizados pela API);
  - `peca`: o texto pedido, a descrição, o número, os `codigos_produto` do par e os produtos da API inteiros, com cada valor rastreado;
  - `quantidade` e `origem_quantidade: "usuário"`;
  - `estoque`: o código do par que tem o disponível e a sua `quantidade_disponivel` (`PRODUTO.QtdProduto`), com evidência;
  - os `alertas` dos produtos do item e `revisao_humana`, que considera também os alertas do veículo.

## MD do pedido para os vendedores

Junto com o JSON, o código grava `{mesmo nome}_pedido_{k}.md`, uma versão legível do mesmo pedido para os vendedores revisarem. O texto é montado a partir do mesmo conteúdo do JSON, para que os itens e os totais sejam os mesmos. Por exceção aprovada pelo usuário (2026-12-07), o MD **traz o nome e o telefone** do cliente. Os dois arquivos são gravados juntos e nunca sobrescrevem outro arquivo: se um deles já existir, nenhum é gravado e a falha vai para as pendências.

```
## Pedido feito em 06/12/2026, às 20:14:20

### Cliente
 Nome: Ana Exemplo   
 Telefone: 11 900000000   

### Itens do Pedido
1. Veículo: **NISSAN FRONTIER, 2004**   
   motor: 4.07 TCA SPRINT 2.8 12V L4 SOHC, DIESEL   
   Item: ==GUIA DE VALVULA MWM SPRINT 4.07/6.07 +0,50== (11.785.580)   
   Quantidade: 1 conjunto de 24 peças   
   Valor do conjunto: R$ 9,57   
   Total: R$ 9,57   
   Revisão: {mensagem do alerta} ({código})   

### Total do pedido: R$ 9,57
```

- A quantidade é `3` para a venda por unidade, com `Valor unitário`, ou `2 conjuntos de 2 peças`, com `Valor do conjunto`.
- No `motor:`, a parte ausente é omitida.
- A linha `Revisão:` só aparece quando o item exige revisão humana. Ela traz os alertas `revisao` do veículo e da peça.

## Pendências e alertas da API

A seção precisa conter **todo** alerta de severidade `revisao` das respostas da API usadas na sessão. A validação do CLAUDE.md confere essa consistência.

## Exemplo (fictício)

Nome, telefone e horários abaixo são fictícios. Os dados do veículo são os do exemplo trabalhado em `api-por-etapa.md`.

```
[14:02:10] Chatbot: Olá! Sou o assistente virtual de peças de motor automotivo.
[14:02:10] Chatbot: Para começar, por favor, informe seu nome e telefone.
[14:02:31] Usuário: Ana Exemplo, (11) 90000-0000
[14:02:31] Chatbot: Como posso ajudar?
[14:02:55] Usuário: Preciso de anel de pistão do March 2015.
[14:02:56] Chatbot: O motor do seu veículo é um destes da lista?
  1. D4D HI-POWER 1.0 16V L4 SOHC
  2. D4D 1.0 L 16V DOHC L4
  3. HR10 1.0 12V L3 DOHC
  4. HR16DE - 1.6L 16V DOHC L4
  5. HR16 - 1.6L 16V DOHC L4
[14:03:20] Usuário: 3
[14:03:20] Chatbot: Veículo encontrado com sucesso: NISSAN MARCH, 2015, motor HR10 1.0 12V L3 DOHC, FLEX.
[14:03:20] Chatbot: Não encontramos anel de pistão para NISSAN MARCH, 2015, motor HR10 1.0 12V L3 DOHC, FLEX.
[14:03:20] Chatbot: Deseja mais alguma peça para esse veículo?

=== Pendências da sessão ===
[REVISÃO] ANO_FIM_AUSENTE: Ano final de fabricação ausente na base; a aplicação foi considerada compatível a partir do ano inicial. | APLICACAO {"CodigoAplicacao": 31483} AnoFimFabricacao = ""
[AMBIGUIDADE] 5 motores candidatos para MARCH 2015; escolha do usuário: 3 (HR10|1.0|12V|L3|DOHC, aplicações 14616 e 14618)
[PEÇA NÃO ENCONTRADA] anel de pistão: NISSAN MARCH, 2015, motor HR10 1.0 12V L3 DOHC, FLEX
```
