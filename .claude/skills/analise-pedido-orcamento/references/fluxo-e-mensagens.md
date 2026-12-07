# Fluxo e mensagens

Detalhe das etapas do `SKILL.md`: os textos fixos, como montar as partes variáveis e as regras de cada etapa.

## Catálogo de mensagens

Use os textos **exatamente** como estão abaixo. As partes entre chaves são preenchidas conforme "Como montar os textos". O que vem do requisito teve só a ortografia corrigida; os textos propostos foram aprovados no plano da skill e podem ser revistos pelo usuário. Toda resposta fixa do chatbot está neste catálogo. Se faltar uma, ela entra aqui (e no teste) antes de ser usada.

| Id | Quando | Texto | Origem |
|---|---|---|---|
| M1 | início da sessão do chatbot | `Olá! Sou o assistente virtual de peças de motor automotivo.` | proposta (o requisito pede uma boas-vindas sem fixar o texto) |
| M2 | logo após M1 | `Para começar, por favor, informe seu nome e telefone.` | proposta |
| M3 | após a identificação, após uma saudação ou ao encerrar um pedido | `Como posso ajudar?` | proposta |
| M4 | mensagem incompreensível | `Desculpe, não compreendi. Poderia reformular a pergunta?` | requisito |
| M5 | assunto fora de peças de motor | `Desculpe. Sou um assistente especializado em informações sobre peças de motor automotivo.` | requisito |
| M6 | falta dado obrigatório | `Poderia, por favor, me informar {dados faltantes}?` | requisito, ortografia corrigida |
| M7 | veículo não encontrado | `Não encontramos este veículo na base {dados do veículo}; certifique-se de que os dados estão corretos.` | requisito, ortografia corrigida |
| M8 | mais de um motor | `O motor do seu veículo é um destes da lista?` | requisito, ortografia corrigida |
| M9 | mais de um combustível | `O combustível do seu veículo é um destes da lista?` | proposta, paralela à M8 |
| M10 | veículo identificado | `Veículo encontrado com sucesso: {dados do veículo}.` | requisito |
| M11 | logo após M10 (só v2; sem uso a partir da v3, mantida para não mudar a numeração) | `A consulta da peça {peça} ainda não está disponível nesta versão. Posso ajudar em algo mais?` | decisão do usuário, texto proposto |
| M12 | "que tipo de pergunta você atende?" | `Atendo exclusivamente consultas sobre peças de motor automotivo.` | proposta |
| M13 | pergunta sobre fornecedor, depois de `Sim. ` ou `Não. ` | `Hoje trabalhamos somente com peças do fornecedor Riosulense.` | proposta (fato confirmado pelo usuário, não evidência da base) |
| M14 | fabricante com veículos na base | `Sim, atendemos veículos {FABRICANTE}.` | proposta |
| M15 | fabricante sem veículos ou fora da base | `Não atendemos veículos {FABRICANTE} no momento.` | proposta |
| M16 | modelo presente na base | `Sim, o modelo {MODELO} consta na nossa base.` | proposta |
| M17 | modelo fora da base | `Não encontramos o modelo {MODELO} na nossa base.` | proposta |
| M18 | mais de um veículo na mesma mensagem | `Recebi pedidos para mais de um veículo. Por qual deles começamos?` | proposta |
| M19 | ao passar para o veículo seguinte | `Vamos agora ao próximo veículo: {dados do veículo}.` | proposta |
| M20 | o usuário não sabe responder à M8 ou à M9, ou esgotou as tentativas | `Sem essa informação não consigo identificar o veículo com segurança. Se souber outro dado do motor, como a cilindrada ou o código, me informe. Posso ajudar em algo mais?` | proposta |
| M21 | telefone inválido | `O telefone precisa ter DDD e número, com 10 ou 11 dígitos. Poderia, por favor, me informar o seu telefone?` | proposta |
| M22 | falha técnica (API fora do ar, erro HTTP, falha da LLM) | `Desculpe, não consegui concluir a consulta por uma falha técnica. Poderia tentar novamente em instantes?` | proposta |
| M23 | ano com quantidade de algarismos diferente de 4 | `O ano de fabricação deve ter 4 algarismos, por exemplo 2008. Poderia, por favor, me informar o ano de fabricação?` | decisão do usuário, texto proposto |
| M24 | coleta encerrada sem os dados obrigatórios ("não sei" ou 3 tentativas inválidas) | `Sem essa informação não consigo identificar o veículo. Posso ajudar em algo mais?` | proposta |
| M25 | mensagem com mais de 500 caracteres | `Sua mensagem é muito longa. Poderia resumi-la em até 500 caracteres?` | decisão do usuário, texto proposto |
| M26 | opções da peça que casam com o pedido (lista numerada abaixo, cada linha com o preço) | `Encontrei estas opções de {peça} para o seu veículo. Qual delas você deseja?` | fase realizar_pedido, texto proposto |
| M27 | peça escolhida sem quantidade, vendida por unidade (`QtdEmbalagem` = 1) | `Qual a quantidade de {peça escolhida}? Preço unitário: {preço}.` | decisão do usuário (preço, 2026-12-06), texto proposto |
| M28 | fim das peças do veículo | `Deseja mais alguma peça para esse veículo?` | decisão do usuário |
| M29 | nenhuma peça do tipo pedido para o veículo | `Não encontramos {peça} para {dados do veículo}.` | fase realizar_pedido, texto proposto |
| M30 | validação do pedido: o cabeçalho, uma linha por item (ver `{itens}`), o total do pedido e a pergunta | `Confira o seu pedido:` · `{itens}` · `Total do pedido: {total}` · `Confirma o pedido?` (uma linha cada) | decisão do usuário (preço e totais, 2026-12-06), texto proposto |
| M31 | pedido confirmado | `Pedido registrado com sucesso. Posso ajudar em algo mais?` | fase realizar_pedido, texto proposto |
| M32 | o cliente não confirmou o pedido | `Informe o item a remover ou a nova quantidade (ex.: "tirar o 2" ou "item 1: 4").` | decisão do usuário (ajustar), texto proposto |
| M33 | quantidade inválida | `A quantidade precisa ser um número inteiro de 1 a 999. Qual a quantidade de {peça escolhida}?` | fase realizar_pedido, texto proposto |
| M34 | só opções aproximadas (o tipo casa, algum detalhe não; lista numerada abaixo) | `Não encontrei exatamente {peça} para o seu veículo. Estas são as opções mais próximas. Alguma delas serve?` | decisão do usuário (aviso se aproximado), texto proposto |
| M35 | veículo encerrado sem M10 (M7, M20 ou M24) com itens no pedido | `Deseja mais alguma peça ou outro veículo? Se não, encerramos o pedido.` | fase realizar_pedido, texto proposto |
| M36 | fechamento com o pedido vazio | `Seu pedido está vazio. Posso ajudar em algo mais?` | fase realizar_pedido, texto proposto |
| M37 | peça recusada pelo cliente ou não escolhida em 3 tentativas | `A peça {peça} não entrou no pedido.` | fase realizar_pedido, texto proposto |
| M38 | 3ª tentativa inválida na validação | `O pedido não foi confirmado e continua em aberto. Posso ajudar em algo mais?` | fase realizar_pedido, texto proposto |
| M39 | item incluído no pedido | `Incluído no pedido: {peça escolhida}, {quantidade do item}, {preço}, total {total}.` | decisão do usuário (preço, 2026-12-06), texto proposto |
| M40 | o disponível (QtdProduto) é maior que 0, mas não cobre a quantidade pedida | `Temos {disponível} de {peça escolhida} em estoque. Deseja essa quantidade?` | decisão do usuário (oferece o disponível), texto proposto |
| M41 | a opção escolhida não tem estoque (QtdProduto 0) | `Não temos {peça escolhida} em estoque. A peça não entrou no pedido.` | regra P21 do usuário, texto proposto |
| M42 | ajuste para uma quantidade acima do disponível | `Não temos estoque para {quantidade} de {peça escolhida}. O item {n} continua com {quantidade anterior}.` | estoque, texto proposto |
| M43 | interface web: conversa encerrada (botão "Encerrar conversa", "sair" ou aba fechada) | `Conversa encerrada. Para começar outra, recarregue a página.` | interface web, texto proposto |
| M44 | a opção escolhida não tem preço confiável (ver "Preço") | `Não temos o preço de {peça escolhida} confirmado. A peça não entrou no pedido.` | decisão do usuário (preço, 2026-12-06), texto proposto |
| M45 | peça escolhida sem quantidade, vendida em conjunto (`QtdEmbalagem` > 1) | `Quantos conjuntos de {peça escolhida} você deseja? Cada conjunto tem {peças por conjunto} peças e custa {preço}.` | decisão do usuário (preço, 2026-12-06), texto proposto |

## Entrada do usuário (segurança)

Antes de qualquer etapa, inclusive a identificação:

1. **Limpeza.** Remova os caracteres de controle e os invisíveis de formatação, como escape ANSI, BOM e inversão de direção do texto. O TXT da sessão grava o texto já limpo.
2. **Limite de tamanho.** Mais de 500 caracteres, contados depois da limpeza: M25, sem chamar a LLM. Com pergunta pendente, conta como tentativa inválida (ver "Tentativas inválidas").
3. **Mascaramento antes da LLM.** O texto que vai para a LLM troca:
   - o nome cadastrado, completo ou só o primeiro nome (com 3 letras ou mais), por `[NOME]`. O sobrenome sozinho não é mascarado, porque pode ser nome de peça, como "Correia" (decisão do usuário);
   - telefones no formato brasileiro, com ou sem DDD e +55, por `[TELEFONE]`;
   - CPF por `[CPF]`;
   - CNPJ por `[CNPJ]`;
   - e-mail por `[EMAIL]`.
   
   Ano, cilindrada, válvulas e códigos de motor nunca são mascarados. O TXT da sessão, que não é versionado, guarda o texto sem máscara.

A LLM não tem ferramentas e nunca escreve a resposta. Por isso, uma tentativa de injeção de prompt só consegue confundir a interpretação da própria mensagem, e o que ela extrair só entra numa resposta como trecho literal do texto do usuário (até 60 caracteres).

## Como montar os textos

- **`{dados faltantes}` (M6):** cada dado leva o artigo: `o modelo do veículo`, `o ano de fabricação`, `a peça desejada`. Vários se juntam com vírgula e "e". Exemplo: `Poderia, por favor, me informar o modelo do veículo e o ano de fabricação?`. Na identificação: `o seu nome`, `o seu telefone`.
- **`{dados do veículo}`:** a M7, a M10 e a M19 usam a **mesma ordem**: `{FABRICANTE} {MODELO}, {ano}[, motor {motorização}][, {combustível}]`. Os colchetes marcam partes que só entram quando há valor. A origem de cada campo muda conforme a mensagem:

  | Campo | M7 e M19 (o que o usuário informou) | M10 (o que a API devolveu) |
  |---|---|---|
  | `FABRICANTE` | `consulta.fabricante.normalizado`, só se o usuário informou o fabricante (ver "Fabricante e modelo") | `fabricante.normalizado` das aplicações do candidato |
  | `MODELO` | `consulta.modelo.normalizado` | `consulta.modelo.normalizado`. Com correspondência só de confiança baixa, a descrição normalizada da aplicação (ver "Casos-limite") |
  | `ano` | `consulta.ano.normalizado` | `consulta.ano.normalizado` |
  | `motorização` | o que o usuário informou, em maiúsculas (a rota não ecoa a motorização) | `motorizacoes_originais[].original` do candidato escolhido, da primeira aplicação mantida |
  | `combustível` | `consulta.combustivel.normalizado`, se informado | o único combustível do candidato, ou o escolhido em M9 |

  Exemplos:
  - M7: `Não encontramos este veículo na base TROLLER T4, 2010; certifique-se de que os dados estão corretos.`
  - M7 com motorização informada: `Não encontramos este veículo na base MARCH, 2015, motor 2.0; certifique-se de que os dados estão corretos.`
  - M10: em `api-por-etapa.md`.
- **`{peça}` (M11, M26, M29, M34, M37):** a peça como o usuário escreveu, em minúsculas. Na M11, vários itens se juntam com vírgula e "e"; nas mensagens do pedido, é uma peça por vez.
- **`{peça escolhida}` (M27, M33, M39, M40 a M42, M44, M45):** `{descrição} ({número})`, com `descricao.normalizado` e `numero_produto.normalizado` da API. Um par "número" × "`#NAC_`número" com a mesma descrição é uma linha só, com o número sem `#NAC_` (decisão do usuário; P4 continua aberta).
- **Linhas das listas M26 e M34:** `{peça escolhida} — {preço da lista}`, com ` — sem estoque` no fim quando o disponível é 0. `{preço da lista}` é `R$ 449,61 a unidade` ou `R$ 9,12 o conjunto de 24 peças`. A opção sem preço confiável leva ` — preço indisponível` no lugar do preço.
- **Valores (`{preço}`, `{total}`):** em reais, no formato brasileiro, `R$ 1.234,56` (ponto nos milhares, vírgula e dois centavos).
- **`{preço}` (M27, M39, M45):** na M27 e na M45, o valor (`R$ 449,61`); na M39, `R$ 449,61 cada` (unidade) ou `R$ 9,12 o conjunto` (conjunto).
- **`{quantidade do item}` (M39):** `quantidade 2` (unidade) ou `2 conjuntos de 24 peças` (conjunto; `1 conjunto de 24 peças` no singular).
- **`{disponível}` (M40), `{quantidade}` e `{quantidade anterior}` (M42):** o número (`87`) na unidade; `87 conjuntos` (`1 conjunto`) no conjunto.
- **`{itens}` (M30):** uma linha por item do pedido, na ordem de inclusão: `Item {n}, {veículo}, {peça}, {quantidade do item}, valor unitário {valor}, total {total do item}` na unidade, ou `…, valor do conjunto {valor}, total {total do item}` no conjunto. `{veículo}` é o `{dados do veículo}` da M10 e `{peça}` é a `{peça escolhida}`. Exemplo: `Item 1, NISSAN LIVINA, 2013, motor MR18DE 1.8 16V L4 DOHC, FLEX, VALVULA ESC NISSAN TIDA 18 16V (54.485.0071), 2 conjuntos de 8 peças, valor do conjunto R$ 49,27, total R$ 98,54`.
- **`{total}` (M30):** a soma dos totais dos itens.
- **Listas (M8, M9, M18):** uma linha por item, numerada a partir de 1, logo abaixo da pergunta:
  ```
  O motor do seu veículo é um destes da lista?
  1. D4D HI-POWER 1.0 16V L4 SOHC
  2. D4D 1.0 L 16V DOHC L4
  ```
  - Motores: na ordem de `candidatos`, com o texto de `motorizacoes_originais[0].original`.
  - Combustíveis: na ordem de `candidatos[].combustiveis`.
  - Veículos (M18): na ordem em que aparecem na mensagem, com os dados que o usuário informou.
  - Guarde a `chave_motor` de cada número para entender a resposta.

## Identificação (etapa 1, só no chatbot)

- **Nome:** qualquer texto não vazio que não seja só número.
- **Telefone:** depois de remover tudo o que não é dígito, deve sobrar **10 ou 11 dígitos** (DDD e número).
- Faltando algum dos dois, peça de novo só o que faltou: `Poderia, por favor, me informar o seu telefone?`. Se o telefone for inválido, use a M21.
- Esta etapa é tratada pelo código, sem LLM e sem FIPE. Nome e telefone ficam só no TXT da sessão e no MD do pedido confirmado (exceção aprovada pelo usuário em 2026-12-07).

## Triagem (etapa 2)

- **Incompreensível** (sequência aleatória de letras, mensagem vazia, texto sem sentido): M4.
- **Fora do tema** (clima, futebol, pedidos que não envolvem peça de motor nem uma pergunta aceitável): M5.
- **Peça que não é de motor** (pneu, retrovisor, para-choque): M5. Na dúvida sobre se a peça é de motor, siga o fluxo; a busca de peças do veículo diz se ela existe (M29 quando não existe).
- **Saudação ou agradecimento** ("oi", "obrigado"): M3.
- **Pergunta aceitável:** etapa 3.
- **Pedido de peça:** etapa 4.

## Perguntas aceitáveis (etapa 3)

Responda cada pergunta da mensagem, na ordem em que aparece.

- **Fornecedor ou fabricante?** Decida antes de responder. "Peças da Nissan" pode ser qualquer um dos dois.
  - "Carros", "veículos" ou "modelos da X": fabricante.
  - "Peças da X" ou "trabalham com X": se X estiver em `GET /v1/fabricantes` (`descricao.normalizado`), é fabricante; senão, fornecedor.
- **Fornecedor.**
  - Riosulense: `Sim. ` seguido de M13.
  - Outro fornecedor: `Não. ` seguido de M13.
  - A informação vem da configuração do chatbot, confirmada pelo usuário. A base não tem coluna de fornecedor. No uso direto, diga isso em "Evidências".
- **Fabricante.** `GET /v1/fabricantes`.
  - `quantidade_aplicacoes` > 0: M14.
  - `quantidade_aplicacoes` = 0 (`FABRICANTE_SEM_VEICULOS`) ou fora da lista: M15, com o nome normalizado. O fabricante cadastrado sem veículos não tem peças.
  - Evidência: `codigo_fabricante` e `quantidade_aplicacoes`.
- **Modelo.** `GET /v1/veiculos?modelo={modelo}`.
  - Há aplicação com correspondência de confiança alta: M16.
  - Só correspondências de confiança baixa: M16 com a descrição da aplicação no lugar do modelo, e pendência `CORRESPONDENCIA_PARCIAL_MODELO`.
  - Sem resultado (`MODELO_NAO_ENCONTRADO`): M17.
- **Tipo de pergunta:** M12.

## Dados obrigatórios (etapa 4)

- Obrigatórios: **modelo**, **ano de fabricação** e **peça**.
- Opcionais: fabricante, motorização e combustível. Quando informados, entram na busca (`fabricante` e `combustivel` como filtros da API; a motorização pela regra de compatibilidade abaixo).
- O ano precisa ter 4 algarismos ("2008") e estar escrito assim na mensagem do usuário.
  - Ano com outra quantidade de algarismos ("Frontier 08"): M23. Não suponha o século.
  - Ano ausente, por extenso ou ambíguo: peça `o ano de fabricação` (M6).
- Dados já informados em mensagens anteriores da conversa continuam valendo. Não pergunte de novo.
- **"Não sei"** em resposta à M6 ou à M23: M24. Registre `[DADO AUSENTE]` com o dado que faltou.
- **Mais de um veículo:** a M18 vem antes da coleta. Cada veículo tem as suas peças; as peças citadas sem veículo valem para todos.

### Depois de um veículo concluído

Vale depois da M10 (inclusive durante o pedido), da M7 ou da M20 (decisão do usuário):
- **Mensagem só com uma peça nova** ("e o pistão?"): reaproveita o veículo já identificado e busca a peça nele (fase realizar_pedido), sem nova identificação.
- **Modelo novo** ("e para o Kicks?"): começa outro veículo, reaproveita a peça e pede o ano (M6).
- Motor e combustível escolhidos **nunca** passam de um veículo para outro.

### Fabricante e modelo

Trate um nome como fabricante **só quando ele estiver em `GET /v1/fabricantes`** (`descricao.normalizado`). Nesse caso, ele sai do modelo e vai no filtro `fabricante`. Qualquer outro nome fica como parte do modelo, na ordem em que o usuário escreveu. Não use conhecimento próprio para decidir que uma palavra é marca.

- "Nissan Frontier 2008": fabricante NISSAN, modelo FRONTIER.
- "Rural Willys, ano 2000": WILLYS não está na base, então o modelo é RURAL WILLYS, sem fabricante.

## Compatibilidade de motor

A mesma regra vale para a motorização informada no pedido (etapa 5) e para a resposta em texto à lista (etapa 6). Compare cada atributo informado com o `motor` do candidato:

| Atributo informado | Exemplos | Casa quando |
|---|---|---|
| cilindrada | "1.8", "1,8", "1.8L", "2.0 litros" | o número, com ponto, é igual a `cilindrada_l` |
| válvulas | "16V", "16 válvulas" | o número é igual a `valvulas` |
| código | "HR16", "YD25ETI" | é igual a um item de `codigos`. Se **nenhum** candidato tiver código igual, vale o prefixo ("YD25" casa YD25ETI, YD25DDTI e "YD25 SELL") |
| cilindros | "L4", "4 cilindros" | é igual a `cilindros` (4 cilindros = L4) |
| comando | "DOHC", "SOHC" | é igual a `comando` |

- Um candidato é compatível quando **todos** os atributos informados casam. Atributo `null` no candidato não casa.
- Aplique a regra a **qualquer** número de candidatos, inclusive a um só (`identificado: true`):
  - nenhum compatível: M7, com a motorização informada;
  - um compatível: o motor está definido;
  - vários: M8 só com os compatíveis.
- Na resposta à lista, aceite também o número do item.

## Respostas às listas (etapas 6 e 7)

- **Resposta que identifica exatamente um item** (número ou texto pela regra de compatibilidade): siga com ele e registre a ambiguidade e a escolha nas pendências.
- **Correção de dado do veículo** ("na verdade é 2010", "é o Versa"): atualize o dado e refaça a busca (etapa 5).
- **"Não sei", "nenhum desses" ou equivalente:** M20. Registre a pendência `[AMBIGUIDADE]` como não resolvida.
  - Com outro veículo pendente, a M19 vem na mesma rodada e a lista se fecha.
  - Sem veículo pendente, a lista fica aberta para **uma** mensagem: se ela trouxer um atributo do motor, aplique a regra de compatibilidade à mesma lista; senão, trate como novo pedido.

### Tentativas inválidas (decisão do usuário)

Enquanto há uma pergunta pendente (M6, M23, M8, M9 ou M18; as do pedido têm regras próprias em "Fase realizar_pedido"), **toda mensagem que não a responde conta como tentativa inválida**: número fora da faixa, texto que casa com nenhum ou com vários itens, pergunta aceitável, saudação, assunto fora do tema, mensagem incompreensível ou pedido novo.
- O chatbot repete a pergunta pendente, sem responder à outra coisa.
- Na **terceira** tentativa inválida seguida, o pedido se encerra:
  - M20 nas listas de motor e de combustível;
  - M24 na coleta de dados e na M18.
- Não contam como tentativa:
  - a correção de dado do veículo;
  - o "não sei", que tem regra própria;
  - a falha técnica.

### Falha técnica (M22)

O estado e os dados da conversa são mantidos. A próxima mensagem é tratada no mesmo estado, sem nova tentativa automática da consulta que falhou.

## Casos-limite

1. **Resposta à lista em texto ou fora da faixa** ("o 2.5", "YD25", "7"): regra de compatibilidade. Se identificar um item, siga. Se casar com vários, repita a lista só com esses. Se não casar com nenhum, repita a lista inteira.
2. **Motorização ou combustível informado no pedido e inexistente para o veículo:**
   - motorização sem candidato compatível, inclusive quando a API devolve um candidato só: M7, com a motorização informada;
   - combustível inexistente: a API devolve `COMBUSTIVEL_NAO_ENCONTRADO`, e a resposta é M7 com o combustível informado.
   - Nunca descarte o dado informado em silêncio para mostrar outros candidatos.
3. **Ano com outra quantidade de algarismos** ("08"): M23. **Ambíguo ou por extenso:** M6. Nunca suponha o século.
4. **Correspondência de modelo com baixa confiança** (`CORRESPONDENCIA_PARCIAL_MODELO`, por exemplo "livina" casando "GRAND LIVINA"). Decisão do usuário na pendência P17:
   - **Se houver aplicações de confiança alta e de baixa:** use só as de alta. Tire dos candidatos as aplicações de baixa (`aplicacoes[].correspondencia.confianca`) e descarte o candidato que ficar sem aplicação. Refaça a lista de combustíveis pelas aplicações mantidas e decida o motor com o que sobrou. Registre a pendência `CORRESPONDENCIA_PARCIAL_MODELO` com as aplicações descartadas.
   - **Se todas forem de baixa:** siga com elas, registre a pendência e, na M10, use como `MODELO` a descrição normalizada da aplicação do candidato escolhido.
5. **Mais de um veículo na mesma mensagem:** M18 com a lista dos veículos, **antes** de pedir qualquer dado que falte. Os itens usam o formato `{dados do veículo}` com o que o usuário informou. Trate um por vez: depois da escolha, colete o que faltar (M6) e siga a etapa 5. Ao terminar o primeiro (fim das peças dele, M7 ou M20), siga com o próximo usando M19. Várias peças para o mesmo veículo são coletadas juntas e tratadas uma por vez no pedido.
6. **Falha técnica** (API fora do ar, erro HTTP, resposta inválida da LLM): M22. Registre a falha nas pendências e mantenha o estado. Não responda de memória.

## Fase realizar_pedido (v3)

Decisões do usuário de 2026-11-28; desenho em `docs/superpowers/specs/2026-11-28-realizar-pedido-design.md`. O objetivo é um pedido confirmado, com peça, veículo, quantidade, preço e total de cada item e o total do pedido, para a fase `preparar_orcamento`. O preço entrou por decisão do usuário de 2026-12-06 (seção "Preço"; desenho em `docs/superpowers/specs/2026-12-06-preco-no-pedido-design.md`).

### Busca

- `POST /v1/veiculos/pecas` com os `codigos_aplicacao` do candidato escolhido, depois da P17. Uma chamada por veículo.
- Peças sem preço (`PrecoProduto` nulo) não aparecem na busca por veículo, porque nunca estiveram no estoque (regra do usuário, 2026-12-06); a API as lista no alerta informativo `PRODUTOS_SEM_PRECO_OCULTOS`. Registre esse alerta como `[INFORMATIVA]`, com os códigos. Não ofereça nem mencione as peças ocultadas.
- **Combustível conflitante** (o mesmo motor com combustíveis diferentes na base): use todas as aplicações do motor. Se o combustível veio no pedido, a busca de motorizações veio filtrada e esconde o conflito: consulte de novo sem o combustível e, se o mesmo `chave_motor` tiver mais de um combustível, use todas as aplicações dele. Registre `[INFORMATIVA]`.

### Regra de seleção (determinística)

As palavras são normalizadas, no singular e sem as vazias (de, da, do, para, com, o, a, um, uma, e, jogo, peça...). A **cabeça** de um texto é a sua primeira palavra.
1. **Tipo** (decisão do usuário: "tipo certo"):
   - 3 quando a cabeça do pedido é a cabeça do grupo da peça ("bronzina" em BRONZINA, "guia de válvula" em GUIAS DE VALVULA);
   - 2 quando a cabeça do pedido é outra palavra do grupo ("pistão" em ANEIS DE PISTAO, "válvula" em SEDES DE VALVULA, "comando de válvulas" em EIXOS DE COMANDO);
   - 0 nos demais casos, e esses ficam fora.

   Fica só o maior tipo. Por quê: em "comando de válvulas", válvula é qualificador, e oferecer válvulas seria errar o tipo.
2. **Detalhe:** fica só quem tem mais palavras do pedido na descrição.
3. **Exato:** tipo 3 e todas as palavras do pedido no grupo ou na descrição.
4. **Resultado:**
   - nenhuma peça: M29;
   - exato com uma linha: escolha direta;
   - exato com várias: M26;
   - não exato: M34 ("opções mais próximas"), sempre com lista e com `[INFORMATIVA]`.

Cada linha é `{descrição} ({número})`, seguida do preço (ver "Como montar os textos"). Um par "número" × "`#NAC_`número" com a mesma descrição é uma linha só.

### Estados e respostas

As respostas curtas são entendidas sem LLM:
- número da lista;
- texto que refina a lista: fica a opção com mais palavras casadas, mas só quando **todas** as palavras da resposta aparecem nas opções mostradas ("e o anel 0,50?" na lista de bronzinas é pedido novo);
- "sim" à lista com uma opção só escolhe essa opção; com várias, a lista se repete sem contar tentativa;
- quantidade de 1 a 999, ou por extenso de "um/uma" a "dez", com "unidade(s)", "peça(s)" ou "jogo(s)" opcionais, inclusive com o nome da peça ("2 bronzinas") ou "quantidade 2". Quantidade com sinal ("-5") é inválida (M33);
- comandos de ajuste ambíguos ("tirar 2 unidades do item 1", "item 1 com 2 a mais") não são executados: a pergunta se repete;
- "sim" e "não";
- "tirar o N" e "item N: Q".

Pedido novo (peça ou veículo) sai do estado atual e segue como no início, **mantendo o pedido**. Pergunta aceitável é respondida, e a pergunta pendente se repete sem contar tentativa. O resto conta como tentativa inválida; a terceira seguida encerra a etapa.

| Estado | Mensagem | Resposta válida | Inválida | Na 3ª inválida |
|---|---|---|---|---|
| escolha da peça | M26 ou M34 | número, refino ou negativa (M37) | repete a lista | M37 e a próxima peça |
| quantidade | M27 (unidade) ou M45 (conjunto) | 1 a 999 (M39) ou negativa (M37) | M33 | M37 e a próxima peça |
| mais peças | M28, ou M35 | peça (mesmo veículo), outro veículo, "sim" (M6 da peça) ou negativa | repete | fecha o veículo |
| validação | M30 | "sim" (M31 e JSON), "não" (M32) ou comando de ajuste | repete a M30 | M38; o pedido continua em aberto |
| ajuste | M32 | comando de ajuste (volta à M30), ou "pronto" ou negativa (M30) | repete a M32 | M30 |

- **Fechar o veículo:**
  - com outro veículo da M18 pendente: M19 e o próximo;
  - senão, com itens no pedido: M30;
  - senão: M36.
- **Veículo que termina sem M10** (M7, M20 ou M24) com itens no pedido: M35. Depois da M20, a lista de motores continua aberta por uma mensagem. "Sim" à M35 pede o veículo e a peça (M6), e não só a peça.
- **Ajuste que esvazia o pedido:** M36.
- **Peças na fila:** a M29 de uma peça não para a fila; a próxima peça vem na mesma resposta.
- **Cada inclusão é uma linha nova** do pedido.

### Preço

Decisão do usuário de 2026-12-06 (pendência P3 resolvida). O `preco` de cada produto vem da API (`PRODUTO.PrecoProduto`), em reais. A `qtd_embalagem` (`PRODUTO.QtdEmbalagem`) diz como o produto é vendido:
- **`QtdEmbalagem` = 1:** por unidade. O preço é **unitário** (exemplo do usuário: pistão).
- **`QtdEmbalagem` > 1:** em **conjunto indivisível** de `QtdEmbalagem` peças. O preço é **do conjunto** (exemplo do usuário: camisas de cilindro em conjunto de 4). Nunca chame esse preço de "unitário" nem o divida pelas peças.

Por quê: a palavra "unitário" num preço de conjunto engana o cliente por um fator de até 24 (a maior embalagem da base).

- **Quantidade:** o cliente pede unidades de venda. "2" de um produto com `QtdEmbalagem` = 4 são 2 conjuntos (8 peças). Não há fração de conjunto.
- **Total do item:** preço da unidade de venda × quantidade. **Total do pedido:** a soma dos itens. Calcule com o valor exato da API (texto decimal), não com ponto flutuante; os centavos são só da exibição.
- **Preço confiável:** entre os códigos da linha que têm preço na base (o par `#NAC_` sem preço fica de fora), todos com preço numérico positivo e `QtdEmbalagem` inteira ≥ 1, iguais entre si. Senão (preço não numérico, zerado ou negativo, preços ou embalagens diferentes no par, `QtdEmbalagem` ausente ou menor que 1):
  - na lista, a linha leva ` — preço indisponível`;
  - escolhida (pela lista ou direta), recebe a **M44** e **não entra** no pedido, como a peça sem estoque. A fila segue;
  - registre `[REVISÃO]` com os códigos e os valores originais de `PrecoProduto` e `QtdEmbalagem`, e `[INFORMATIVA]` com a peça que não entrou.
- **Ordem na escolha:** primeiro o preço (M44), depois o estoque (M41, M40), depois a quantidade (M27 ou M45).
- **JSON do pedido:** cada item traz `preco` (moeda `BRL`, unidade de venda, peças por unidade de venda, valor, total do item, código e as evidências de `PrecoProduto` e `QtdEmbalagem`); o pedido traz `moeda` e `total_pedido`. Os totais precisam bater com valor × quantidade e com a soma dos itens.

### Estoque (QtdProduto)

`quantidade_disponivel` de cada produto vem da API (`PRODUTO.QtdProduto`; significado confirmado pelo usuário em 2026-12-01). Ela conta unidades de venda: conjuntos quando `QtdEmbalagem` > 1 (decisão do usuário de 2026-12-06). O disponível de uma linha é o maior entre os códigos do par `#NAC_`, sem somar, e desconta o que já está no pedido da mesma linha. Valor ausente ou negativo conta como 0.
- **Na lista (M26, M34):** a linha com disponível 0 ganha ` — sem estoque` no fim, depois do preço. A quantidade exata não aparece na lista.
- **Escolha de uma linha sem estoque** (pela lista ou direta): M41. A peça não entra, e a fila segue sem perguntar a quantidade.
- **Quantidade acima do disponível** (positivo): M40, que oferece o disponível. "Sim" inclui o disponível (M39); "não" tira a peça (M37). Na terceira tentativa inválida, M37.
- **Ajuste acima do disponível** ("item N: Q"): M42 e a M30 de novo. Nada muda no pedido.
- **Registro:** `[INFORMATIVA]` para peça sem estoque e para oferta aceita ou recusada; o JSON do item traz `estoque` (o código e a `quantidade_disponivel` com evidência).
