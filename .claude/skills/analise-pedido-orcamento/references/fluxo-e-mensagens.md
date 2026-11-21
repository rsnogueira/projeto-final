# Fluxo e mensagens

Detalhe das etapas do `SKILL.md`: os textos fixos, como montar as partes variáveis e as regras de cada etapa.

## Catálogo de mensagens

Use os textos **exatamente** como estão abaixo. As partes entre chaves são preenchidas conforme "Como montar os textos". O que vem do requisito teve só a ortografia corrigida; os textos propostos foram aprovados no plano da skill e podem ser revistos pelo usuário.

| Id | Quando | Texto | Origem |
|---|---|---|---|
| M1 | início da sessão do chatbot | `Olá! Sou o assistente virtual de peças de motor automotivo.` | proposta (o requisito pede uma boas-vindas sem fixar o texto) |
| M2 | logo após M1 | `Para começar, por favor, informe seu nome e telefone.` | proposta |
| M3 | após a identificação, ou após uma saudação | `Como posso ajudar?` | proposta |
| M4 | mensagem incompreensível | `Desculpe, não compreendi. Poderia reformular a pergunta?` | requisito |
| M5 | assunto fora de peças de motor | `Desculpe. Sou um assistente especializado em informações sobre peças de motor automotivo.` | requisito |
| M6 | falta dado obrigatório | `Poderia, por favor, me informar {dados faltantes}?` | requisito, ortografia corrigida |
| M7 | veículo não encontrado | `Não encontramos este veículo na base {dados do veículo}; certifique-se de que os dados estão corretos.` | requisito, ortografia corrigida |
| M8 | mais de um motor | `O motor do seu veículo é um destes da lista?` | requisito, ortografia corrigida |
| M9 | mais de um combustível | `O combustível do seu veículo é um destes da lista?` | proposta, paralela à M8 |
| M10 | veículo identificado | `Veículo encontrado com sucesso: {dados do veículo}.` | requisito |
| M11 | logo após M10 (v2) | `A consulta da peça {peça} ainda não está disponível nesta versão. Posso ajudar em algo mais?` | decisão do usuário, texto proposto |
| M12 | "que tipo de pergunta você atende?" | `Atendo exclusivamente consultas sobre peças de motor automotivo.` | proposta |
| M13 | pergunta sobre fornecedor | `Hoje trabalhamos somente com peças do fornecedor Riosulense.` | proposta (fato confirmado pelo usuário, não evidência da base) |

## Como montar os textos

- **`{dados faltantes}` (M6):** cada dado leva o artigo: `o modelo do veículo`, `o ano de fabricação`, `a peça desejada`. Vários se juntam com vírgula e "e". Exemplo: `Poderia, por favor, me informar o modelo do veículo e o ano de fabricação?`. Na identificação: `o seu nome`, `o seu telefone`.
- **`{dados do veículo}` (M7):** o que o usuário informou, como a API ecoa em `consulta` (`normalizado`): modelo, ano e, se informados, combustível e motorização, separados por vírgula. Exemplo: `Não encontramos este veículo na base TROLLER T4, 2010; certifique-se de que os dados estão corretos.`
- **`{dados do veículo}` (M10):** `{FABRICANTE} {MODELO}, {ano}, motor {motorização}, {combustível}`.
  - `FABRICANTE`: `fabricante.normalizado` das aplicações do candidato.
  - `MODELO`: `consulta.modelo.normalizado`.
  - `motorização`: `motorizacoes_originais[0].original` do candidato escolhido.
  - `combustível`: o único combustível do candidato, ou o escolhido em M9.
  - Exemplo em `api-por-etapa.md`.
- **`{peça}` (M11):** a peça como o usuário escreveu, em minúsculas. Vários itens se juntam com vírgula e "e".
- **Listas (M8, M9):** uma linha por item, numerada a partir de 1, logo abaixo da pergunta:
  ```
  O motor do seu veículo é um destes da lista?
  1. D4D HI-POWER 1.0 16V L4 SOHC
  2. D4D 1.0 L 16V DOHC L4
  ```
  - Motores: na ordem de `candidatos`, com o texto de `motorizacoes_originais[0].original`.
  - Combustíveis: na ordem de `candidatos[].combustiveis`.
  - Guarde a `chave_motor` de cada número para entender a resposta.

## Identificação (etapa 1, só no chatbot)

- **Nome:** qualquer texto não vazio que não seja só número.
- **Telefone:** depois de remover tudo o que não é dígito, deve sobrar **10 ou 11 dígitos** (DDD e número).
- Faltando algum dos dois, ou se o telefone for inválido, peça de novo só o que faltou: `Poderia, por favor, me informar o seu telefone?`.
- Esta etapa é tratada pelo código, sem LLM e sem FIPE. Nome e telefone ficam só no TXT da sessão.

## Triagem (etapa 2)

- **Incompreensível** (sequência aleatória de letras, mensagem vazia, texto sem sentido): M4.
- **Fora do tema** (clima, futebol, pedidos que não envolvem peça de motor nem uma pergunta aceitável): M5.
- **Peça que não é de motor** (pneu, retrovisor, para-choque): M5. Na dúvida sobre se a peça é de motor, siga o fluxo; a v2 não consulta peças.
- **Saudação ou agradecimento** ("oi", "obrigado"): M3.
- **Pergunta aceitável:** etapa 3.
- **Pedido de peça:** etapa 4.

## Perguntas aceitáveis (etapa 3)

Responda cada pergunta da mensagem, na ordem em que aparece.

- **Fornecedor.**
  - Riosulense: `Sim. ` seguido de M13.
  - Outro fornecedor: `Não. ` seguido de M13.
  - A informação vem da configuração do chatbot, confirmada pelo usuário. A base não tem coluna de fornecedor. No uso direto, diga isso em "Evidências".
- **Fabricante.** `GET /v1/fabricantes`. Procure o fabricante em `descricao.normalizado`.
  - `quantidade_aplicacoes` > 0: `Sim, atendemos veículos {FABRICANTE}.`.
  - `quantidade_aplicacoes` = 0 (`FABRICANTE_SEM_VEICULOS`): `Não atendemos veículos {FABRICANTE} no momento.`. O fabricante está cadastrado, mas sem veículos, então não há peças para ele.
  - Fora da lista: a mesma resposta negativa, com o nome como o usuário escreveu.
  - Evidência: `codigo_fabricante` e `quantidade_aplicacoes`.
- **Modelo.** `GET /v1/veiculos?modelo={modelo}`.
  - `total` > 0: `Sim, o modelo {MODELO} consta na nossa base.`.
  - Sem resultado (`MODELO_NAO_ENCONTRADO`): `Não encontramos o modelo {MODELO} na nossa base.`.
  - Correspondência de baixa confiança: ver "Casos-limite".
- **Tipo de pergunta:** M12.

## Dados obrigatórios (etapa 4)

- Obrigatórios: **modelo**, **ano de fabricação** e **peça**.
- Opcionais: motorização e combustível. Quando informados, entram na busca.
- O fabricante é opcional. Se informado, entra no filtro `fabricante`.
- O ano precisa ter 4 dígitos ("2008"). Ano com 2 dígitos ("Frontier 08"), por extenso ou ambíguo conta como ausente: peça `o ano de fabricação`. Não suponha o século.
- Dados já informados em mensagens anteriores da conversa continuam valendo. Não pergunte de novo.

## Respostas às listas (etapas 6 e 7)

- Aceite o número ("3") ou um texto que corresponda a **exatamente um** item ("HR10", "o de 12 válvulas").
- Número fora da faixa, texto que corresponde a mais de um item ou a nenhum: repita a pergunta com a mesma lista.
- Registre nas pendências a ambiguidade e a escolha do usuário.

## Casos-limite

1. **Resposta à lista em texto ou fora da faixa** ("o 2.5", "YD25", "7"): só aceite quando corresponder a exatamente um item; senão repita M8 ou M9.
2. **Motor ou combustível informado no pedido e inexistente para o veículo** (`MOTOR_NAO_ENCONTRADO`, `COMBUSTIVEL_NAO_ENCONTRADO`): é veículo não encontrado (M7) com os dados informados, inclusive o motor ou o combustível. Não descarte o filtro em silêncio para mostrar outros candidatos.
3. **Ano com 2 dígitos ou ambíguo:** peça o ano (M6). Nunca suponha o século.
4. **Correspondência de modelo com baixa confiança** (`CORRESPONDENCIA_PARCIAL_MODELO`, por exemplo "livina" casando "GRAND LIVINA"): siga o fluxo, mas registre a pendência e não apresente o veículo como certo. Em M10, mostre o modelo da descrição da aplicação para o usuário perceber a diferença.
5. **Mais de um veículo na mesma mensagem:** pergunte por qual começar e trate um veículo por vez. Várias peças para o mesmo veículo são coletadas juntas e aparecem juntas em M11.
