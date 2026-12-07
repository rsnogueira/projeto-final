---
name: analise-pedido-orcamento
description: Procedimento do projeto para analisar pedidos de orçamento de peças de motor automotivo e conduzir a conversa do chatbot de vendas - triagem da mensagem, dados obrigatórios (modelo, ano, peça), identificação do veículo e do motor pela API local, perguntas complementares de motor e combustível, busca das peças do veículo e montagem do pedido (escolha, quantidade, preço por unidade ou por conjunto, validação com totais), mensagens fixas, pendências e evidências. Use sempre que a tarefa envolver um pedido de peça para um veículo (por exemplo, bronzina do Frontier 2008), perguntas sobre fornecedor, fabricante ou modelo atendidos, ou a implementação, os testes ou a revisão do chatbot e do seu fluxo de conversa, mesmo que a skill não seja citada.
---

# Análise de pedidos de orçamento de peças de motor

Este é o procedimento do projeto para entender um pedido em linguagem natural ("Preciso de uma bronzina do Frontier 2008") e identificar o veículo e o motor com dados da API local. Ele tem dois usos:

1. **Referência do chatbot**, no terminal e na página web (Gradio), (`chatbot_vendas`: a v2 e a fase `realizar_pedido` da v3). Ao implementar, testar ou revisar o chatbot, o comportamento descrito aqui é o que o código deve produzir, mensagem por mensagem.
2. **Uso direto no Claude Code.** Quando alguém fizer um pedido nesta sessão, siga o mesmo fluxo (ver "Uso direto").

O `CLAUDE.md` do repositório prevalece sobre esta skill em caso de conflito.

## Princípios, e por que existem

- **Só vale o que a API devolve.** A base tem problemas conhecidos: preços ausentes, combustíveis conflitantes, registros sobrepostos. Completar um valor com conhecimento próprio esconde esses problemas e produz uma resposta que parece certa e não é. Conhecimento do agente, web e FIPE não são evidência.
- **O motor só está identificado quando a API deixa exatamente um candidato.** Escolher o motor "mais provável" leva à peça errada, e o erro só aparece quando o cliente tenta montar a peça. Com mais de um candidato, pergunte.
- **Ausente é `null` e vira pendência.** Um dado faltando é informação para a revisão humana. Nunca troque por zero, texto vazio ou suposição.
- **A LLM interpreta, o código decide.** No chatbot, a LLM só faz a triagem e extrai os dados do pedido em saída estruturada. O código conduz o fluxo, chama a API e responde com as mensagens fixas. Isso deixa o fluxo determinístico e testável e impede que um valor sem evidência chegue ao usuário.
- **Dados pessoais ficam fora da LLM e da FIPE.** Nome e telefone são tratados pelo código e só aparecem no TXT da sessão e no MD do pedido confirmado, que é feito para os vendedores (exceção aprovada pelo usuário em 2026-12-07). Nenhum dos dois é versionado, e o JSON do pedido não traz esses dados.
- **As mensagens do catálogo são usadas literalmente.** O requisito fixa os textos. Improvisar outra frase quebra os testes do chatbot e a comparação com o requisito. Os textos estão em `references/fluxo-e-mensagens.md`.

## Alcance (v3, fase `realizar_pedido`)

O chatbot identifica o veículo e **realiza o pedido**: busca as peças do veículo na API (`POST /v1/veiculos/pecas`), o cliente escolhe cada peça e a quantidade, valida o pedido e o confirma. Por quê: o pedido confirmado é a entrada da fase seguinte, `preparar_orcamento`.
- **Preço em reais, como a base o vende** (decisão do usuário de 2026-12-06; seção "Preço" da referência). `QtdEmbalagem` = 1: o produto é vendido por unidade e o preço é **unitário**. `QtdEmbalagem` > 1: é vendido em **conjunto indivisível** de `QtdEmbalagem` peças e o preço é **do conjunto**. A quantidade pedida e o estoque contam unidades de venda (conjuntos). Por quê: chamar de "unitário" o preço de um conjunto de 24 peças faria o cliente entender um valor 24 vezes errado. O preço aparece na lista (M26/M34), na escolha (M27 ou M45), na inclusão (M39) e na validação (M30, com o total de cada item e do pedido). Opção sem preço confiável não entra no pedido (M44). Descontos, frete e o restante do orçamento continuam na fase `preparar_orcamento`.
- **Sem sinônimos.** Peça não encontrada é informada (M29) e registrada para revisão humana.
- **Estoque pela `QtdProduto`** (quantidade disponível, exposta pela API como `quantidade_disponivel`; significado confirmado pelo usuário em 2026-12-01). Peça sem estoque é informada (M41) e não entra no pedido; quantidade acima do disponível recebe a oferta do disponível (M40); ajuste acima do disponível, a M42. Não diga que há estoque sem o valor da API.

## Fluxo

Os códigos M1 a M45 são as mensagens fixas de `references/fluxo-e-mensagens.md`, e cada etapa tem os detalhes lá. As chamadas à API, os campos lidos e o que fazer com cada alerta estão em `references/api-por-etapa.md`.

1. **Abertura e identificação** (só no chatbot): M1 e M2. Peça nome e telefone e valide pelas regras da referência. Faltando algum, peça de novo só o que faltou. Depois, M3.
2. **Triagem.** Mensagem incompreensível: M4. Mensagem compreensível que não trata de peça de motor nem de uma pergunta aceitável: M5. Saudação ou agradecimento: responda com M3.
3. **Perguntas aceitáveis.** Fornecedor (M13), fabricante (M14/M15), modelo (M16/M17) e tipo de pergunta atendida (M12). Fabricante e modelo são respondidos com dados da API, nunca de memória. "Peças da X", com X em `/v1/fabricantes`, é pergunta de fabricante, não de fornecedor.
4. **Dados obrigatórios.** Modelo, ano de fabricação com 4 dígitos e peça. Fabricante, motorização e combustível são opcionais. Um nome só é fabricante se estiver em `/v1/fabricantes`. Se faltar algum obrigatório, use M6 com **todos** os que faltam. Ano com outra quantidade de algarismos ("08"): M23. Repita até completar ou até a terceira tentativa inválida seguida; depois, M24. "Não sei": M24. Não consulte a API antes disso. Mais de um veículo na mensagem: M18 antes da coleta, e um veículo por vez.
5. **Busca do veículo.** `GET /v1/veiculos/motorizacoes` com modelo e ano, mais o combustível e o fabricante, se o usuário informou.
   - Correspondência de modelo mista (confiança alta e baixa): use só as aplicações de confiança alta (regra P17).
   - Motorização informada: aplique a regra de compatibilidade de motor **a qualquer número de candidatos, inclusive um só**.
   - Sem candidato (modelo inexistente, ano fora da faixa, combustível inexistente ou nenhum motor compatível): M7 com os dados que o usuário informou.
6. **Ambiguidade de motor.** Mais de um candidato: M8 e a lista numerada.
   - Aceite a resposta que identificar exatamente um item, pelo número ou pela regra de compatibilidade.
   - Correção de dado do veículo: refaça a etapa 5.
   - "Não sei", "nenhum": M20.
   - Qualquer outra mensagem, inclusive pergunta aceitável, saudação ou pedido novo, conta como tentativa inválida: repita a M8. Na terceira seguida, M20.
7. **Ambiguidade de combustível.** Com o motor definido e mais de um combustível nesse candidato: M9 e a lista numerada, com as mesmas saídas da etapa 6. O motor vem antes do combustível, na ordem do requisito.
8. **Veículo encontrado.** M10 com os dados do veículo e, na mesma resposta, a etapa 9 para as peças pedidas.
9. **Pedido** (fase `realizar_pedido`; regras completas em "Fase realizar_pedido" de `references/fluxo-e-mensagens.md`).
   - Busque as peças das aplicações do candidato escolhido. Com combustível conflitante na base, use todas as aplicações do motor (decisão do usuário).
   - Para cada peça pedida, aplique a regra de seleção: nenhuma do tipo pedido, M29; correspondência exata com uma linha, escolha direta; exata com várias, M26; só aproximadas, M34. Cada linha da lista traz o preço da opção. A quantidade vem do pedido, ou da M27 (unidade) ou da M45 (conjunto).
   - Ao escolher, confira primeiro o preço (seção "Preço" da referência): sem preço confiável → M44, e a peça não entra.
   - Cada item incluído recebe a M39, com o preço e o total do item. Sem mais peças na fila, M28. Uma peça nova reaproveita o veículo; outro veículo volta à etapa 5 e **mantém o pedido**.
   - Antes de incluir, confira o disponível (seção "Estoque (QtdProduto)" da referência): 0 → M41; menor que o pedido → M40; na lista, a linha sem estoque leva " — sem estoque".
   - Ao fechar: o próximo veículo pendente (M19), ou a M30 com os itens, os valores e o total do pedido. "Não" leva à M32 (ajuste, e a M30 volta recalculada); "sim" confirma (M31) e grava o JSON do pedido e, ao lado, o MD para os vendedores (ver `references/registro-sessao.md`).
   - Motor e combustível não passam de um veículo para outro.

Falha técnica (API fora do ar, erro HTTP, falha da LLM): M22, com registro nas pendências. Nunca responda de memória.

Um conflito da base, como o mesmo motor em combustíveis diferentes (`COMBUSTIVEL_CONFLITANTE`), **continua como pendência de revisão** mesmo depois da resposta do usuário. A resposta resolve a conversa, não o dado.

## Verificação antes de responder

Antes de enviar a resposta, confira:

- todo valor apresentado (fabricante, modelo, ano, motor, combustível) veio de uma resposta da API desta conversa, e você sabe de quais códigos de aplicação;
- nenhum motor ou combustível foi escolhido por suposição;
- todo alerta de severidade `revisao` das respostas usadas está nas pendências, com a evidência;
- dados ausentes estão como ausentes (`null`), não completados;
- toda peça apresentada (descrição e número) veio da resposta de peças da API para as aplicações do veículo, e nenhuma foi escolhida por suposição;
- todo preço apresentado é o `preco.normalizado` da API para a opção, rotulado como "unitário" só com `QtdEmbalagem` = 1 e como "do conjunto" quando maior, e todo total é preço × quantidade (somado no pedido), sem arredondar além dos centavos da exibição;
- nenhuma informação da FIPE foi apresentada como dado da base.

## Pendências

Registre:
- os alertas de severidade `revisao`, com código, mensagem e evidência (tabela, chave e coluna);
- as ambiguidades e como foram resolvidas (ex.: "5 motores candidatos; o usuário escolheu o 3");
- os dados ausentes que afetam a identificação;
- a peça não encontrada para o veículo, a escolha de cada opção de peça, a opção sem preço confiável (com os valores da base) e o pedido confirmado (ou não confirmado ao encerrar);
- qualquer divergência entre a FIPE e a base.

No chatbot, as pendências vão para a seção final do TXT da sessão (`references/registro-sessao.md`). No uso direto, vão para o fim da resposta.

## Uso direto (Claude Code)

Quando o pedido chega nesta sessão, e não pelo chatbot:

- Pule a abertura e a identificação (etapa 1) e não gere TXT. Arquivos de saída são sempre gerados por código.
- Siga as etapas 2 a 8 com as mesmas mensagens fixas. Se precisar de uma resposta do usuário (M6, M8, M9), pare na pergunta e espere.
- A API precisa estar no ar: `.venv\Scripts\python.exe -m catalogo_pecas servidor`, em `http://127.0.0.1:8000`. Confira com `GET /v1/saude`. Se não estiver no ar e você não puder subi-la, diga que não é possível consultar a base. Não responda de memória.
- Termine a resposta com duas seções curtas:
  - **Evidências:** as chamadas feitas e os códigos de aplicação de cada valor apresentado;
  - **Pendências:** a lista acima, ou "nenhuma".

## FIPE (opcional)

O servidor MCP `fipex` ajuda a **interpretar e confirmar** o que o usuário informou. Por exemplo: o modelo existe? de que fabricante é? em que anos? A ferramenta `search_vehicles` (consulta em texto livre, com filtros `year_min`/`year_max`) devolve fabricante, versões, combustível e **ano-modelo**. Atenção:

- **ano-modelo** não é **ano de fabricação**, que é o que a base usa;
- a FIPE nunca define motor, compatibilidade nem nenhum valor apresentado como da base. O veículo apresentado vem da API;
- o preço que a FIPE devolve é do **veículo**. Nunca o mostre;
- divergência entre FIPE e base vira pendência, e falha na consulta à FIPE não interrompe o fluxo;
- nunca envie nome ou telefone à FIPE.

## Onde aprofundar

- `references/fluxo-e-mensagens.md`: catálogo de mensagens (M1 a M45), fase realizar_pedido (seleção, preço, estoque), entrada do usuário (limpeza, limite de 500 caracteres e mascaramento antes da LLM), tentativas inválidas, reaproveitamento depois de um veículo concluído, montagem dos textos variáveis, separação de fabricante e modelo, regra de compatibilidade de motor, regras de identificação, ano, listas e casos-limite (inclusive a regra P17).
- `references/api-por-etapa.md`: endpoint por etapa, campos usados, alerta → ação e um exemplo trabalhado (March 2015).
- `references/registro-sessao.md`: formato do TXT da sessão do chatbot.
- No repositório: `docs/api.md` (contrato completo da API), `docs/dados.md` (normalização e problemas da base), `docs/pendencias.md` (decisões em aberto) e `Documentacao/requisito/requisito_preliminar_chatbot.txt` (requisito).
