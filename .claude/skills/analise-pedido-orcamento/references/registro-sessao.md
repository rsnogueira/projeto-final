# Registro da sessão (TXT do chatbot)

O chatbot da v2 grava cada sessão num arquivo TXT. O arquivo é gerado **pelo código** e nunca editado à mão. Ele fica em `saidas/`, que está no `.gitignore`, porque contém dados pessoais (nome e telefone). No uso direto pelo Claude Code não há TXT.

## Arquivo

- **Pasta:** `saidas/chat/`.
- **Nome:** `ddmmaaaa_chat_{#}.txt`.
  - A data é a do início da sessão.
  - O `{#}` é sequencial no dia e começa em 1: o próximo número é o maior já existente naquela data mais 1.
  - Exemplos: `20112026_chat_1.txt`, `20112026_chat_2.txt`.
- **Codificação:** UTF-8, preservando acentos.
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
[AMBIGUIDADE] <o que era ambíguo>; escolha do usuário: <escolha> (ou: não resolvida)
[DADO AUSENTE] <dado> | <evidência>
[PEÇA NÃO CONSULTADA] <peça>: consulta de peças fora da v2
[INFORMATIVA] <ex.: veículo fora da base, faixas disponíveis>
[FIPE] <divergência entre FIPE e base, se houver>
[FALHA] <falha técnica: chamada, código HTTP ou erro da LLM>
```

- No `[REVISÃO]` de `CORRESPONDENCIA_PARCIAL_MODELO` com a regra P17, liste as aplicações descartadas.

Sem nenhuma pendência, a seção traz uma única linha: `Nenhuma pendência.`.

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
[14:03:20] Chatbot: A consulta da peça anel de pistão ainda não está disponível nesta versão. Posso ajudar em algo mais?

=== Pendências da sessão ===
[REVISÃO] ANO_FIM_AUSENTE: Ano final de fabricação ausente na base; a aplicação foi considerada compatível a partir do ano inicial. | APLICACAO {"CodigoAplicacao": 31483} AnoFimFabricacao = ""
[AMBIGUIDADE] 5 motores candidatos para MARCH 2015; escolha do usuário: 3 (HR10|1.0|12V|L3|DOHC, aplicações 14616 e 14618)
[PEÇA NÃO CONSULTADA] anel de pistão: consulta de peças fora da v2
```
