# Chatbot v2 (prova de conceito no terminal): desenho

**Data:** 2026-11-20.

**Referências obrigatórias** (o construtor lê antes de planejar):
- `CLAUDE.md`, sobretudo as seções Escopo v2, Regras de engenharia, Confiabilidade dos dados e Validação;
- a skill do projeto, `.claude/skills/analise-pedido-orcamento/` (`SKILL.md` e as três referências), que fixa o comportamento mensagem por mensagem;
- `docs/api.md`, o contrato da API.

Este documento decide **como** construir. O **quê** está na skill.

## Intenção

Ter um chatbot de terminal que conduza a conversa do requisito preliminar: das boas-vindas até "Veículo encontrado com sucesso" e o aviso da M11. Os dados vêm da API local (v1), e o Gemini é usado só para interpretar o que o usuário escreve.

É uma prova de conceito usada **só pelo usuário, durante o desenvolvimento**. Ela precisa mostrar que o fluxo da skill funciona com uma LLM real, sem que nenhum valor sem evidência chegue à resposta. Na v3, o mesmo núcleo ganha a consulta de peças.

## Objetivos

- Implementar o fluxo da skill (etapas 1 a 8), com as mensagens M1 a M24 literais (M23 e M24 entram na skill no início do plano), as regras de compatibilidade de motor, a P17, a separação de fabricante e modelo e as saídas das listas.
- Gravar um TXT por sessão no formato de `references/registro-sessao.md`, com a seção de pendências.
- Rodar os cenários da Validação 5 do CLAUDE.md em testes automatizados, sem rede.
- Permitir uma execução real com o Gemini, de forma manual, com a chave do usuário.

## Fora do escopo (não-objetivos)

- Consulta de peças, preços e orçamento (v3).
- FIPE. Fica só um ponto de encaixe (ver "Ponto de encaixe da FIPE").
- Interface web, Colab, sinônimos.
- Instalação para terceiros, empacotamento e configuração para outras máquinas.

## O que tornaria isto um fracasso, mesmo funcionando (anti-objetivos)

- Uma resposta ao usuário com texto gerado pela LLM, ou com valor (motor, combustível, fabricante) que não veio da API.
- O chatbot abrir o SQLite ou importar `orcamento_pecas` em produção (nos testes isso é permitido; ver Testes).
- A chave da LLM em arquivo, no TXT, em log ou em mensagem de erro.
- Nome ou telefone enviados à LLM.
- Testes que dependam de rede ou da chave.

## Abordagens consideradas

| Opção | Troca | Decisão |
|---|---|---|
| **SDK oficial `google-genai`** | Saída estruturada com Pydantic e resposta já validada; uma dependência mantida pelo Google. Prende ao Gemini, mas só no adaptador. | **escolhida pelo usuário** |
| SDK `openai` no endpoint compatível do Gemini | Troca de provedor por configuração; depende de uma camada de compatibilidade que costuma ficar atrás do SDK oficial. | descartada |
| HTTP direto com a biblioteca padrão | Nenhuma dependência; mais código próprio para esquema e erros. | descartada |

A arquitetura (o código conduz, a LLM só interpreta) não estava em discussão: o CLAUDE.md e a skill a fixam.

## Decisões do usuário

- Terminal local pelo `.venv`. Alcance até a identificação do veículo. TXT por sessão com pendências no fim. Gemini, com a chave em variável de ambiente.
- FIPE fica para depois.
- Só o usuário roda, durante o desenvolvimento: um comando simples, documentação curta e mensagens de falha diretas.
- SDK `google-genai`.
- **Ano com outra quantidade de algarismos** ("Frontier 08"): o chatbot informa que o ano deve ter 4 algarismos e pede o ano de novo, com uma mensagem nova, a M23.
- **Depois de um veículo concluído** (M10+M11, M7 ou M20):
  - uma mensagem só com peça nova ("e o pistão?") reaproveita o veículo já identificado e responde só a M11 com a nova peça;
  - um modelo novo ("e para o Kicks?") começa outro veículo, reaproveita a peça e pede o ano (M6);
  - motor e combustível nunca passam de um veículo para outro.
- **Mensagem que não responde à pergunta pendente** (M6, M8, M9 ou M18): pergunta aceitável, saudação, fora do tema, incompreensível ou pedido novo **contam como tentativa inválida**. O chatbot repete a pergunta pendente e, na terceira tentativa inválida seguida, encerra o pedido: M20 nas listas de motor e combustível, M24 na coleta de dados. Correção de dado do veículo ("na verdade é 2010") e "não sei" seguem as regras próprias da skill e não contam como tentativa.

## Desenho

### Pacote

Pacote próprio na raiz do repositório: **`chatbot_pecas/`**, irmão de `orcamento_pecas/`. Execução com `.venv\Scripts\python.exe -m chatbot_pecas`. Cada módulo tem uma responsabilidade:

| Módulo | Responsabilidade |
|---|---|
| `config.py` | Lê as variáveis de ambiente (abaixo). Sem a chave, não sobe. |
| `mensagens.py` | O catálogo M1 a M22, literal, mais as funções que montam `{dados faltantes}`, `{dados do veículo}` (a mesma ordem para M7, M10 e M19) e as listas numeradas. |
| `api.py` | Cliente da API v1, com as funções `saude`, `motorizacoes(modelo, ano, fabricante=None, combustivel=None)`, `fabricantes` e `veiculos(modelo)`. Recebe um **transporte** injetável `(metodo, caminho, parametros) → (status, json)`: em produção, `urllib` da biblioteca padrão; nos testes, o `TestClient` da API. Erro de rede, HTTP ≥ 500 ou JSON inválido vira `FalhaTecnica`. Um 4xx de validação também, porque o código não deveria gerá-lo. |
| `interpretacao.py` | O modelo Pydantic `Interpretacao`, o protocolo `Interpretador` e a implementação `InterpretadorGemini`. |
| `compatibilidade.py` | A regra de compatibilidade de motor da skill: extrai atributos de um texto livre e filtra candidatos. São funções puras. |
| `selecao.py` | A regra P17, sobre a resposta de `/motorizacoes`: descarta as aplicações de confiança baixa quando há alguma de alta e recalcula candidatos e combustíveis. |
| `pendencias.py` | Coleta das pendências a partir dos alertas das respostas usadas e dos eventos da conversa (ambiguidade, peça não consultada, falha), com deduplicação. |
| `registro.py` | O TXT da sessão: nome, linhas, seção de pendências. O relógio e a pasta são injetáveis. |
| `fluxo.py` | A máquina de estados `Conversa`, com `iniciar() → list[str]` e `responder(texto) → list[str]`. Não faz entrada nem saída. Recebe `Interpretador`, cliente da API e `Registro`. |
| `__main__.py` | O laço do terminal: lê uma linha, chama `responder` e imprime. Encerra com `sair`, EOF ou Ctrl+C, e em todos os casos grava as pendências e informa o caminho do TXT. |

### Configuração

| Variável | Obrigatória | Padrão |
|---|---|---|
| `GEMINI_API_KEY` | sim | — |
| `CHATBOT_MODELO` | não | `gemini-3.5-flash-lite` |
| `ORCAMENTO_API_URL` | não | `http://127.0.0.1:8000` |
| `CHATBOT_SAIDA` | não | `saidas/chat` |

Na partida, **antes da M1**, o chatbot confere a chave e chama `GET /v1/saude`. Se faltar a chave ou a API não responder, ele imprime uma instrução no terminal e termina com código 1, sem abrir sessão. A instrução diz qual variável definir ou como subir a API. Não é mensagem do catálogo, porque ainda não há conversa.

### Interpretação (a única parte com LLM)

Uma chamada por mensagem do usuário, **exceto**:
- na etapa de identificação, que é tratada só pelo código;
- nas respostas às listas que o código resolve sozinho: número do item, ou texto que a regra de compatibilidade resolve.

O `InterpretadorGemini` usa `response_schema=Interpretacao` e temperatura 0. Recebe um prompt de sistema fixo e a mensagem do usuário, mais um **contexto** curto: o estado atual (por exemplo, "aguardando escolha de motor") e os dados já coletados. Nunca recebe nome, telefone ou o histórico inteiro.

Esboço do esquema (os nomes exatos ficam com o construtor):

```
Interpretacao:
  compreensivel: bool
  intencao: pedido | pergunta | saudacao | nao_sei | correcao | fora_do_tema | outra
  perguntas: list[ {tipo: fornecedor | fabricante_ou_fornecedor | modelo | tipo_de_pergunta,
                    nome: str|null} ]       # respondidas antes do pedido, na mesma rodada
  veiculos: list[ {modelo: str|null, ano: str|null, motorizacao: str|null,
                   combustivel: str|null, pecas: list[str]} ]   # mais de um → M18
  pecas_gerais: list[str]   # peças citadas sem veículo: valem para todos os veículos
```

O esquema não tem campo de fabricante. O código separa o fabricante do modelo pelos nomes de `/v1/fabricantes`, como manda a skill.

Regras do prompt de sistema:
- extrair exatamente o que o usuário escreveu, sem completar nem corrigir valores;
- devolver o ano como texto, como escrito;
- deixar o fabricante dentro do modelo, na ordem em que o usuário escreveu;
- não responder ao usuário.

**Conferência do que a LLM extraiu** (antes de usar qualquer valor):
- **Ano:** precisa aparecer no texto do usuário, como escrito. Com 4 algarismos, segue. Com outra quantidade, como "08", vai a M23. Nunca se completa o século.
- **Modelo, motorização, combustível, peças e nomes perguntados:** cada valor precisa aparecer na mensagem do usuário, sem diferenciar maiúsculas e acentos. Plural e singular contam como o mesmo ("bronzinas" e "bronzina"). Um valor que não aparecer é descartado e conta como ausente, e o fluxo pede o dado (M6) quando ele é obrigatório. Um erro de digitação ("Fronter") segue como escrito e cai na M7. (Escolha minha; ver "Escolhas minhas".)

Uma `Interpretacao` inválida ou um erro do SDK viram `FalhaTecnica`.

**Dados pessoais nas mensagens seguintes:** antes de chamar a LLM, o código mascara na mensagem o nome e o telefone já coletados na identificação. A comparação do nome ignora maiúsculas e acentos; a do telefone usa só os dígitos. Não se mascaram outras sequências de dígitos, para não apagar ano nem código de motor.

**Fornecedor ou fabricante.** O código decide, não a LLM, pela regra da skill: um nome que esteja em `/v1/fabricantes` é pergunta de fabricante.

### Estados da conversa

| Estado | Entrada esperada | Saídas possíveis |
|---|---|---|
| `IDENTIFICACAO` | nome e telefone (sem LLM) | M6 com o que faltou; M21; ao completar, M3 → `LIVRE` |
| `LIVRE` | qualquer mensagem | perguntas respondidas primeiro (M12, M13 com prefixo, M14–M17), depois o pedido; M4, M5, M3 |
| `COLETA` | completar modelo, ano e peça | M6 ou M23 até completar → busca; "não sei" → M24; 3 tentativas inválidas → M24 |
| `ESCOLHA_VEICULO` | resposta à M18 | o veículo escolhido → coleta ou busca; 3 tentativas inválidas → M24 |
| `ESCOLHA_MOTOR` | resposta à M8 | item → combustível ou M10; correção → busca; "não sei" → M20; 3 tentativas inválidas → M20 |
| `ESCOLHA_COMBUSTIVEL` | resposta à M9 | as mesmas saídas da M8 |

Em `COLETA`, `ESCOLHA_VEICULO`, `ESCOLHA_MOTOR` e `ESCOLHA_COMBUSTIVEL`, toda mensagem que não responde à pergunta pendente conta como tentativa inválida (decisão do usuário): o chatbot repete a pergunta pendente. Isso vale para pergunta aceitável, saudação, fora do tema, incompreensível ou pedido novo.

**M18 (mais de um veículo):** a M18 vem primeiro, listando os veículos no formato `{dados do veículo}` com o que o usuário informou. Depois, a coleta (M6) é feita só para o veículo escolhido. Cada veículo tem as suas peças, e as `pecas_gerais` valem para todos.

**Depois da M20:**
- com outro veículo pendente, a M19 vem na mesma rodada e a lista se fecha;
- sem veículo pendente, a lista fica aberta para **uma** mensagem: se ela trouxer um atributo de motor, aplica-se a regra de compatibilidade à mesma lista; senão, a mensagem é tratada em `LIVRE`.

**Depois da M22 (falha técnica):** estado e dados são mantidos. A próxima mensagem é tratada no mesmo estado, sem nova tentativa automática, e a falha não conta como tentativa inválida.

Busca:
1. `/motorizacoes`;
2. regra P17;
3. compatibilidade com a motorização informada;
4. M7, M8, M9 ou M10 + M11.

Depois de M10 + M11, M7 ou M20, a conversa segue com o próximo veículo pendente (M19) ou volta para `LIVRE`. O que é reaproveitado depois disso segue a decisão do usuário em "Decisões do usuário".

### Mensagens novas e ajuste da skill

O plano começa por uma atualização da skill, feita via `skill-creator` como manda o CLAUDE.md. Ela acrescenta ao catálogo (e a `MENSAGENS_FIXAS` no teste da skill):

| Id | Quando | Texto proposto |
|---|---|---|
| M23 | ano com quantidade de algarismos diferente de 4 | `O ano de fabricação deve ter 4 algarismos, por exemplo 2008. Poderia, por favor, me informar o ano de fabricação?` |
| M24 | coleta encerrada sem os dados obrigatórios ("não sei" ou 3 tentativas inválidas) | `Sem essa informação não consigo identificar o veículo. Posso ajudar em algo mais?` |

A mesma atualização registra na skill:
- a contagem de tentativas inválidas para M6, M8, M9 e M18;
- o reaproveitamento depois de um veículo concluído;
- a conferência do ano;
- a M18 antes da coleta;
- o comportamento depois da M20 e da M22.

Hoje a skill não cobre esses pontos.

### Pendências e TXT

- **Coleta.**
  - Todo alerta com `severidade: "revisao"` das respostas da API usadas na sessão vai para `[REVISÃO]`, inclusive `DADO_AUSENTE`.
  - Deduplicação por (código do alerta, chave da evidência): o mesmo alerta da mesma aplicação aparece uma vez.
  - Um alerta com várias evidências vira uma linha `[REVISÃO]` por evidência.
  - Os eventos da conversa vão para as outras categorias da skill: `[AMBIGUIDADE]`, `[PEÇA NÃO CONSULTADA]`, `[INFORMATIVA]` e `[FALHA]`.
  - `[DADO AUSENTE]` registra o dado obrigatório que nunca foi informado: quando a M24 encerra uma coleta, ou quando a sessão termina com um pedido em `COLETA`.
- **Registro.**
  - Cada linha é gravada assim que a mensagem é enviada ou recebida, com flush. Assim, uma queda não perde a conversa.
  - A seção de pendências é gravada no encerramento, inclusive com Ctrl+C.
- **Nome do arquivo.** `ddmmaaaa_chat_{#}.txt` em `CHATBOT_SAIDA`. O `{#}` é o maior número já existente no dia, mais 1. O arquivo é criado na partida, com o modo `x`, para não sobrescrever outro.

### Ponto de encaixe da FIPE

O fluxo recebe um `ConfirmadorVeiculo` opcional, que por padrão não faz nada. Ele só pode gerar pendência `[FIPE]`, nunca mudar a resposta. Não há cliente MCP nem dependência nova agora.

### Dependências

- `google-genai`, com a versão instalada fixada no `requirements.txt`, numa seção "chatbot". A instalação no `.venv` acontece na execução do plano aprovado.
- O cliente HTTP usa `urllib`, sem dependência nova.
- `tests/test_requirements.py` passa a varrer também `chatbot_pecas/`.
- Um teste novo garante que `orcamento_pecas/` não importa `google.genai` (regra do CLAUDE.md).

### Testes

- **Unitários (sem base e sem rede):** `mensagens`, `compatibilidade`, `selecao`, `pendencias` e `registro`. Valores esperados tirados à mão da skill, por exemplo:
  - "YD25" no Frontier 2008 → 3 candidatos;
  - "HR16" no March 2015 → 1;
  - Sentra 2016 "1.8" → 0;
  - Livina 2013 com a P17 → MR18DE, aplicação 15568.
- **Conversa (fluxo completo):** `Conversa` com um `InterpretadorFalso` (respostas `Interpretacao` roteirizadas por cenário), a API real em processo pelo `TestClient`, sobre a base em modo leitura (marcador `base_real`), e `Registro` em diretório temporário. Um teste por cenário:
  - os da Validação 5 do CLAUDE.md;
  - os 11 cenários de `evals/evals.json`, com as mesmas mensagens esperadas;
  - os cenários das decisões deste documento:
    - M23 ("Frontier 08");
    - tentativas inválidas até a M20 e até a M24;
    - reaproveitamento ("e o pistão?", "e para o Kicks?");
    - conferência que descarta um valor que a LLM inventou;
    - mascaramento de nome e telefone;
    - pergunta e pedido na mesma mensagem;
    - M18 com dois veículos.
  - Cada teste confere as mensagens exatas, o TXT (nome, formato das linhas, pendências) e a regra JSON × TXT: todo alerta de revisão das respostas usadas está no TXT.
- **Gemini real:** um teste com marcador `llm_real`, pulado a menos que `GEMINI_API_KEY` e `CHATBOT_TESTE_LLM_REAL=1` estejam definidas. Ele roda 2 ou 3 mensagens reais só pelo `InterpretadorGemini` e confere que a `Interpretacao` sai válida. Nunca roda na suíte padrão.

### Documentação

- `docs/chatbot.md`: como rodar, as variáveis de ambiente, onde fica o TXT e como rodar o teste com o Gemini real.
- `CLAUDE.md`: comando do chatbot em "Comandos" e `chatbot_pecas` no "Mapa do código".

### Validação (CLAUDE.md)

- Os itens 1 a 5 da Validação.
- Para o item 5, os testes de conversa acima.
- Uma sessão manual com o Gemini real, feita pelo usuário, com o TXT conferido. O que não for executado fica registrado como pendente.

## Escolhas minhas (para o usuário conferir)

- **Conferência estrita dos valores extraídos pela LLM**, além do ano: modelo, motorização, combustível, peças e nomes perguntados precisam aparecer no texto do usuário. Na sua resposta você tratou só do ano; estendi a conferência aos outros campos porque o CLAUDE.md proíbe completar valores e só o prompt não garante isso.
- Nome e telefone já coletados são mascarados nas mensagens seguintes antes de irem à LLM.
- Sem campo de fabricante no esquema da LLM: o código separa o fabricante pelos nomes de `/v1/fabricantes`.
- Pergunta e pedido na mesma mensagem (em `LIVRE`): primeiro as perguntas, depois o pedido, na mesma rodada.
- M18 antes da coleta, com as peças por veículo.
- Depois da M20: M19 imediata se houver veículo pendente; senão, lista aberta para uma mensagem.
- Depois da M22: estado mantido, sem nova tentativa automática, sem contar como tentativa inválida.
- `[DADO AUSENTE]` para o dado obrigatório nunca informado.
- Textos da M23 e da M24.
- Nome do pacote `chatbot_pecas` e nomes das variáveis de ambiente.
- `urllib` em vez de `httpx` no cliente da API.
- Partida que confere a chave e a API antes da M1, terminando com código 1 se faltar algo.
- `sair`, EOF e Ctrl+C encerram a sessão, sem mensagem de despedida no catálogo.
- Só o estado e os dados coletados vão para a LLM, nunca o histórico inteiro.
- Resposta à lista resolvida pelo código antes de chamar a LLM.
- Pendências: uma linha por evidência, deduplicadas, e `DADO_AUSENTE` em `[REVISÃO]`.
- Teste com o Gemini real isolado por marcador e variável de ambiente.

## Fica com o construtor

- Nomes internos de funções e classes além dos citados, a redação do prompt de sistema e a divisão em tarefas.
- Como o código extrai nome e telefone de texto livre na identificação, respeitando a regra da skill (10 ou 11 dígitos; nome não vazio).
- O formato exato da instrução de partida (chave ausente, API fora do ar).
