---
name: analise-pedido-orcamento
description: Procedimento do projeto para analisar pedidos de orçamento de peças de motor automotivo e conduzir a conversa do chatbot da v2 - triagem da mensagem, dados obrigatórios (modelo, ano, peça), identificação do veículo e do motor pela API local, perguntas complementares de motor e combustível, mensagens fixas do requisito, pendências e evidências. Use sempre que a tarefa envolver um pedido de peça para um veículo (por exemplo, bronzina do Frontier 2008), perguntas sobre fornecedor, fabricante ou modelo atendidos, ou a implementação, os testes ou a revisão do chatbot e do seu fluxo de conversa, mesmo que a skill não seja citada.
---

# Análise de pedidos de orçamento de peças de motor

Este é o procedimento do projeto para entender um pedido em linguagem natural ("Preciso de uma bronzina do Frontier 2008") e identificar o veículo e o motor com dados da API local. Ele tem dois usos:

1. **Referência do chatbot da v2.** Ao implementar, testar ou revisar o chatbot, o comportamento descrito aqui é o que o código deve produzir, mensagem por mensagem.
2. **Uso direto no Claude Code.** Quando alguém fizer um pedido nesta sessão, siga o mesmo fluxo (ver "Uso direto").

O `CLAUDE.md` do repositório prevalece sobre esta skill em caso de conflito.

## Princípios, e por que existem

- **Só vale o que a API devolve.** A base tem problemas conhecidos: preços ausentes, combustíveis conflitantes, registros sobrepostos. Completar um valor com conhecimento próprio esconde esses problemas e produz uma resposta que parece certa e não é. Conhecimento do agente, web e FIPE não são evidência.
- **O motor só está identificado quando a API deixa exatamente um candidato.** Escolher o motor "mais provável" leva à peça errada, e o erro só aparece quando o cliente tenta montar a peça. Com mais de um candidato, pergunte.
- **Ausente é `null` e vira pendência.** Um dado faltando é informação para a revisão humana. Nunca troque por zero, texto vazio ou suposição.
- **A LLM interpreta, o código decide.** No chatbot, a LLM só faz a triagem e extrai os dados do pedido em saída estruturada. O código conduz o fluxo, chama a API e responde com as mensagens fixas. Isso deixa o fluxo determinístico e testável e impede que um valor sem evidência chegue ao usuário.
- **Dados pessoais ficam fora da LLM e da FIPE.** Nome e telefone são tratados pelo código e só aparecem no TXT da sessão, que não é versionado.
- **As mensagens do catálogo são usadas literalmente.** O requisito fixa os textos. Improvisar outra frase quebra os testes do chatbot e a comparação com o requisito. Os textos estão em `references/fluxo-e-mensagens.md`.

## Alcance da v2

A v2 vai até **identificar o veículo**. A API é usada só para veículos: motorizações, combustíveis, fabricantes e modelos. Mesmo que o usuário peça preço, **não consulte peças nem preços** (`/v1/pecas` e afins ficam para a v3). Depois de "veículo encontrado", avise que a consulta da peça ainda não está disponível (M11) e registre a peça nas pendências.

## Fluxo

Os códigos M1 a M13 são as mensagens fixas de `references/fluxo-e-mensagens.md`, e cada etapa tem os detalhes lá. As chamadas à API, os campos lidos e o que fazer com cada alerta estão em `references/api-por-etapa.md`.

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
8. **Veículo encontrado.** M10 com os dados do veículo e, em seguida, M11 com a peça pedida. Se houver outro veículo pendente na conversa, siga com ele (M19). Depois disso:
   - uma mensagem só com peça nova reaproveita o veículo (só a M11);
   - um modelo novo começa outro veículo e pede o ano;
   - motor e combustível não passam de um veículo para outro.

Falha técnica (API fora do ar, erro HTTP, falha da LLM): M22, com registro nas pendências. Nunca responda de memória.

Um conflito da base, como o mesmo motor em combustíveis diferentes (`COMBUSTIVEL_CONFLITANTE`), **continua como pendência de revisão** mesmo depois da resposta do usuário. A resposta resolve a conversa, não o dado.

## Verificação antes de responder

Antes de enviar a resposta, confira:

- todo valor apresentado (fabricante, modelo, ano, motor, combustível) veio de uma resposta da API desta conversa, e você sabe de quais códigos de aplicação;
- nenhum motor ou combustível foi escolhido por suposição;
- todo alerta de severidade `revisao` das respostas usadas está nas pendências, com a evidência;
- dados ausentes estão como ausentes (`null`), não completados;
- nenhuma peça, preço ou informação da FIPE foi apresentada como dado da base.

## Pendências

Registre:
- os alertas de severidade `revisao`, com código, mensagem e evidência (tabela, chave e coluna);
- as ambiguidades e como foram resolvidas (ex.: "5 motores candidatos; o usuário escolheu o 3");
- os dados ausentes que afetam a identificação;
- a peça pedida e não consultada (v2);
- qualquer divergência entre a FIPE e a base.

No chatbot, as pendências vão para a seção final do TXT da sessão (`references/registro-sessao.md`). No uso direto, vão para o fim da resposta.

## Uso direto (Claude Code)

Quando o pedido chega nesta sessão, e não pelo chatbot:

- Pule a abertura e a identificação (etapa 1) e não gere TXT. Arquivos de saída são sempre gerados por código.
- Siga as etapas 2 a 8 com as mesmas mensagens fixas. Se precisar de uma resposta do usuário (M6, M8, M9), pare na pergunta e espere.
- A API precisa estar no ar: `.venv\Scripts\python.exe -m orcamento_pecas servidor`, em `http://127.0.0.1:8000`. Confira com `GET /v1/saude`. Se não estiver no ar e você não puder subi-la, diga que não é possível consultar a base. Não responda de memória.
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

- `references/fluxo-e-mensagens.md`: catálogo de mensagens (M1 a M25), entrada do usuário (limpeza, limite de 500 caracteres e mascaramento antes da LLM), tentativas inválidas, reaproveitamento depois de um veículo concluído, montagem dos textos variáveis, separação de fabricante e modelo, regra de compatibilidade de motor, regras de identificação, ano, listas e casos-limite (inclusive a regra P17).
- `references/api-por-etapa.md`: endpoint por etapa, campos usados, alerta → ação e um exemplo trabalhado (March 2015).
- `references/registro-sessao.md`: formato do TXT da sessão do chatbot.
- No repositório: `docs/api.md` (contrato completo da API), `docs/dados.md` (normalização e problemas da base), `docs/pendencias.md` (decisões em aberto) e `Documentacao/requisito/requisito_preliminar_chatbot.txt` (requisito).
