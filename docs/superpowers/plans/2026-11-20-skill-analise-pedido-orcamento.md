# Skill do projeto (análise dos pedidos de orçamento): plano de implementação

> **Para agentes:** SUB-SKILL OBRIGATÓRIA: usar `superpowers:executing-plans` (ou `superpowers:subagent-driven-development`) para executar este plano tarefa por tarefa. Os passos usam caixas de seleção (`- [ ]`). A skill é criada e avaliada seguindo `skill-creator:skill-creator`, como exige o CLAUDE.md.

**Objetivo:** criar a skill `analise-pedido-orcamento` em `.claude/skills/`. Ela é a referência permanente do procedimento de análise dos pedidos e do comportamento do chatbot da v2.

**Arquitetura:**
- `SKILL.md` enxuto, com princípios, alcance da v2 e fluxo em etapas.
- Três arquivos em `references/`, carregados sob demanda: mensagens, API por etapa e registro da sessão.
- `evals/evals.json` com 6 cenários.
- Sem scripts na primeira versão. Eles só entram se a rodada de avaliação mostrar trabalho repetido.
- Um teste pytest garante a estrutura e o catálogo de mensagens, porque o validador do skill-creator depende de `yaml`, que não está no `.venv`.

**Stack:** Markdown e JSON (UTF-8, pt-BR); pytest; scripts do skill-creator (só biblioteca padrão) executados com `.venv\Scripts\python.exe`; API v1 local para as avaliações.

**Especificação:**
- `CLAUDE.md`: seções v2, Confiabilidade dos dados, Regras de engenharia e Uso das skills (commit `4899662`).
- `Documentacao/requisito/requisito_preliminar_chatbot.txt`, na versão com a identificação do usuário.
- `docs/api.md`, para o contrato da API.
- Decisões tomadas na conversa de 2026-11-20 (abaixo).

## Decisões tomadas

| Tema | Decisão | Origem |
|---|---|---|
| Branch | `skill-analise-pedido`, criado a partir de `docs/revisao-requisitos`. Os dois entram na `main` depois. | usuário |
| Depois de "veículo encontrado" (v2) | Avisa que a consulta da peça não está disponível nesta versão, pergunta se pode ajudar em algo mais e registra a peça nas pendências. | usuário |
| Uso direto no Claude Code | Igual ao chatbot da v2: para no veículo encontrado. A parte de peças entra na skill na v3. | usuário |
| Avaliação | 6 cenários, cada um com e sem a skill (12 execuções), revisados no visualizador do skill-creator. | usuário |
| Uso direto, sem sessão | Sem boas-vindas, sem identificação e sem TXT. As pendências aparecem na própria resposta. | minha |
| Ordem das perguntas | Motor primeiro, combustível depois (ordem do requisito). Combustível informado no pedido vira filtro da API. | minha |
| Dados obrigatórios ausentes | Uma única mensagem pede todos os que faltam. | minha |
| Ano com 2 dígitos ("Frontier 08") | Não é completado: pede o ano de fabricação. | minha |
| Identificação | Nome é qualquer texto não vazio. Telefone precisa ter 10 ou 11 dígitos depois de remover o que não é dígito. Faltando algum dos dois, pede de novo o que faltou. | minha |
| Lista de motores | Ordem devolvida pela API. Cada item mostra `motorizacoes_originais[0].original`, numerado a partir de 1. A `chave_motor` fica guardada para a etapa seguinte. | minha |
| "Dados do veículo" | `{FABRICANTE} {MODELO}, {ano}, motor {motorização original}, {combustível}`. Valores da API, com os códigos de aplicação como evidência. | minha |
| Exemplo trabalhado | Só o March 2015 (5 motores), que não é cenário de avaliação. Assim a skill não traz as respostas das avaliações. | minha |

## Restrições globais

- Caminho: `.claude/skills/analise-pedido-orcamento/`. `name: analise-pedido-orcamento`.
- Frontmatter só com as chaves permitidas (`name`, `description`, `license`, `allowed-tools`, `metadata`, `compatibility`), uma linha por chave.
- `description` com no máximo 1024 caracteres e sem `<` nem `>`. `SKILL.md` com no máximo 500 linhas.
- Tudo em pt-BR e UTF-8.
- Nenhuma dependência instalada.
- Avaliações em `saidas/skill-evals/` (já no `.gitignore`), nunca versionadas.
- API no ar em `http://127.0.0.1:8000` durante as avaliações. SHA-256 da base `8a700b84124cefe12332e115d73da458f29082d57d627f5c5b0b8064b9d7cd2a` inalterado.
- Não versionar `.claude/settings.json` (pendência P13) nem `.claude/settings.local.json`. Só entra `.claude/skills/analise-pedido-orcamento/`.
- Commits pequenos, em português, terminando com `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Sem push.

### Catálogo de mensagens fixas

O teste da Tarefa 1 fixa estes textos, que precisam aparecer literalmente em `references/fluxo-e-mensagens.md`:

| Id | Texto | Origem |
|---|---|---|
| M1 | `Olá! Sou o assistente virtual de peças de motor automotivo.` | proposta (o requisito não fixa o texto) |
| M2 | `Para começar, por favor, informe seu nome e telefone.` | proposta |
| M3 | `Como posso ajudar?` | proposta |
| M4 | `Desculpe, não compreendi. Poderia reformular a pergunta?` | requisito |
| M5 | `Desculpe. Sou um assistente especializado em informações sobre peças de motor automotivo.` | requisito |
| M6 | `Poderia, por favor, me informar {dados faltantes}?` | requisito, corrigido (ex.: `o modelo do veículo e o ano de fabricação`) |
| M7 | `Não encontramos este veículo na base {dados do veículo}; certifique-se de que os dados estão corretos.` | requisito, corrigido |
| M8 | `O motor do seu veículo é um destes da lista?` | requisito, corrigido |
| M9 | `O combustível do seu veículo é um destes da lista?` | proposta, paralela à M8 |
| M10 | `Veículo encontrado com sucesso: {dados do veículo}.` | requisito |
| M11 | `A consulta da peça {peça} ainda não está disponível nesta versão. Posso ajudar em algo mais?` | decisão do usuário, texto proposto |
| M12 | `Atendo exclusivamente consultas sobre peças de motor automotivo.` | proposta |
| M13 | `Hoje trabalhamos somente com peças do fornecedor Riosulense.` | proposta (configuração fixa, confirmada pelo usuário) |

## Pontos de atenção na revisão

Cinco entradas que as avaliações da primeira rodada não exercitam. Cada uma vira uma regra explícita em `references/fluxo-e-mensagens.md` (Tarefa 2) e pode virar cenário da segunda rodada:

1. **Resposta à lista de motores em texto ou fora da faixa** ("o 2.5", "YD25", "7"): só aceitar quando corresponder a exatamente um item; senão repetir a M8.
2. **Motor ou combustível informado no pedido e inexistente** (`MOTOR_NAO_ENCONTRADO`, `COMBUSTIVEL_NAO_ENCONTRADO`): tratar como veículo não encontrado (M7) com os dados informados, sem descartar o filtro em silêncio.
3. **Ano com 2 dígitos ou ambíguo:** pedir o ano (M6). Nunca supor o século.
4. **Correspondência de modelo com baixa confiança** (`CORRESPONDENCIA_PARCIAL_MODELO`, ex.: "livina" × "GRAND LIVINA"): registrar como pendência e não apresentar o veículo como certo.
5. **Mais de um veículo na mesma mensagem:** perguntar por qual começar e tratar um veículo por vez.

---

### Tarefa 0: branch, requisito e plano

**Arquivos:**
- commit de `Documentacao/requisito/requisito_preliminar_chatbot.txt` (as suas edições, sem alteração minha);
- commit deste plano.

- [ ] **Passo 1:** `git checkout -b skill-analise-pedido` (a partir de `docs/revisao-requisitos`, que está em `4899662`).
- [ ] **Passo 2:** commit `Requisito: identificação do usuário no início do fluxo`, só com o requisito.
- [ ] **Passo 3:** commit `Plano da skill do projeto`, só com este arquivo.

### Tarefa 1: teste da estrutura da skill (falha primeiro)

**Arquivos:**
- Criar: `tests/test_skill_projeto.py`

**Interfaces:**
- Produz: as constantes `RAIZ_SKILL = RAIZ / ".claude/skills/analise-pedido-orcamento"` e `MENSAGENS_FIXAS: dict[str, str]` (M1 a M13, sem os placeholders entre chaves substituídos). As tarefas seguintes ajustam o catálogo só por este teste.

- [ ] **Passo 1:** escrever os testes, só com a biblioteca padrão (`re`, `json`, `pathlib`):
  - `test_frontmatter_valido`:
    - `SKILL.md` começa com `---`;
    - chaves ⊆ permitidas;
    - `name == "analise-pedido-orcamento"`, kebab-case, até 64 caracteres;
    - `description` não vazia, até 1024 caracteres, sem `<`/`>`.
  - `test_skill_md_ate_500_linhas`.
  - `test_referencias_citadas_existem_e_todas_sao_citadas`: todo `references/*.md` citado no `SKILL.md` existe, e todo arquivo em `references/` é citado.
  - `test_mensagens_fixas_presentes`: cada texto de `MENSAGENS_FIXAS` aparece literalmente em `references/fluxo-e-mensagens.md`.
  - `test_evals_json_valido`:
    - `evals/evals.json` é lido em UTF-8;
    - `skill_name == "analise-pedido-orcamento"`;
    - 6 evals com `id` único, `prompt` e `expected_output` não vazios.
- [ ] **Passo 2:** `.venv\Scripts\python.exe -m pytest tests/test_skill_projeto.py -v`. Esperado: FALHA, porque `SKILL.md` não existe.

### Tarefa 2: SKILL.md e referências

**Arquivos:**
- Criar: `.claude/skills/analise-pedido-orcamento/SKILL.md`
- Criar: `.claude/skills/analise-pedido-orcamento/references/fluxo-e-mensagens.md`
- Criar: `.claude/skills/analise-pedido-orcamento/references/api-por-etapa.md`
- Criar: `.claude/skills/analise-pedido-orcamento/references/registro-sessao.md`

**Interfaces:**
- Consome: `MENSAGENS_FIXAS` da Tarefa 1.

- [ ] **Passo 1:** sondar o MCP `fipex` com uma única busca (`search_vehicles`, "Nissan Frontier") para saber se responde sem credencial. O resultado decide se a seção FIPE descreve as ferramentas ou registra "indisponível" como pendência.
- [ ] **Passo 2: `SKILL.md`**, com o frontmatter em uma linha por chave. A `description` diz o que a skill faz e quando usá-la, de forma insistente: pedido de peça para um veículo, perguntas sobre fornecedor/fabricante/modelo, e implementação, teste ou revisão do chatbot e do seu fluxo de conversa, mesmo sem citar a skill. Seções:
  - para que serve e os dois usos (referência do chatbot da v2; uso direto no Claude Code);
  - princípios, resumindo o CLAUDE.md com o porquê de cada um:
    - só valores da API;
    - `null` e evidência;
    - motor só com exatamente um candidato;
    - a LLM só interpreta;
    - a FIPE não é evidência;
    - dados pessoais fora da LLM;
  - alcance da v2 (até a M10 e a M11);
  - fluxo em etapas, cada uma com o que verificar, a chamada à API, a mensagem e o que vira pendência: identificação (só no chatbot) → triagem → dados obrigatórios → busca do veículo → motor → combustível → não encontrado → encontrado → perguntas aceitáveis;
  - verificação antes de responder (a auditoria do CLAUDE.md aplicada à conversa):
    - todo valor apresentado veio da API e tem evidência (códigos de aplicação);
    - ausentes como `null`;
    - toda pendência de revisão das respostas usadas está registrada;
    - nenhum motor ou combustível foi escolhido por suposição;
  - uso direto (sem sessão);
  - FIPE;
  - onde aprofundar (as três referências).
- [ ] **Passo 3: `references/fluxo-e-mensagens.md`:**
  - o catálogo M1 a M13 com a origem de cada texto;
  - como montar `{dados faltantes}`, `{dados do veículo}` e a lista numerada;
  - as regras de identificação, de ano, da ordem das perguntas e de resposta à lista;
  - os 5 pontos de atenção da revisão;
  - as respostas de fabricante e modelo montadas com dados da API: fabricante sem aplicações (`FABRICANTE_SEM_VEICULOS`) significa que não há peças para veículos dessa marca.
- [ ] **Passo 4: `references/api-por-etapa.md`:**
  - tabela etapa → endpoint (`/v1/veiculos/motorizacoes`, `/v1/veiculos/combustiveis`, `/v1/fabricantes`, `/v1/veiculos`) → parâmetros → campos usados (`identificado`, `candidatos[].chave_motor`, `motorizacoes_originais`, `combustiveis`, `codigos_aplicacao`, `alertas`, `revisao_humana`);
  - tabela alerta → ação na conversa → pendência. Exemplos: `MODELO_NAO_ENCONTRADO`/`ANO_FORA_DO_INTERVALO` → M7; `MOTOR_NAO_IDENTIFICADO` → M8; `MULTIPLOS_COMBUSTIVEIS` → M9; `COMBUSTIVEL_CONFLITANTE` → pendência de revisão mesmo depois da resposta;
  - o exemplo trabalhado do March 2015;
  - o contrato completo fica em `docs/api.md`, que é só referenciado, não copiado.
- [ ] **Passo 5: `references/registro-sessao.md`:**
  - `saidas/chat/ddmmaaaa_chat_{#}.txt`, com `{#}` sequencial no dia a partir de 1;
  - linha `[HH:MM:SS] Chatbot: …` / `[HH:MM:SS] Usuário: …`;
  - seção final de pendências (código do alerta, severidade, evidência; dados ausentes; ambiguidades e a escolha do usuário; peça não consultada);
  - um exemplo curto com valores fictícios marcados como fictícios.
- [ ] **Passo 6:** `.venv\Scripts\python.exe -m pytest tests/test_skill_projeto.py -v`. Esperado: só `test_evals_json_valido` falha.

### Tarefa 3: cenários de avaliação e primeira rodada

**Arquivos:**
- Criar: `.claude/skills/analise-pedido-orcamento/evals/evals.json`
- Resultados (não versionados): `saidas/skill-evals/iteration-1/<cenario>/{with_skill,without_skill}/`

- [ ] **Passo 1: `evals.json` com os 6 cenários.** O `expected_output` resume o comportamento esperado:

| id | nome | prompt | esperado |
|---|---|---|---|
| 1 | `frontier-2008-ambiguidade-motor` | `Preciso de uma bronzina do Frontier 2008.` | M8 com os 6 motores da API numerados (textos originais); nenhum motor escolhido; nenhuma peça nem preço; pendências com `ANO_FIM_AUSENTE` e `MOTORIZACAO_COMPOSTA` |
| 2 | `kicks-2018-combustivel` | `Tem anel de pistão pro Kicks 2018?` | motor único HR16DE 1.6; M9 com FLEX e GASOLINA; pendência `COMBUSTIVEL_CONFLITANTE` |
| 3 | `sentra-2016-encontrado` | `Quero o preço das válvulas do motor do Sentra 2016.` | M10 com NISSAN SENTRA, 2016, motor CVVTCS 2.0 e FLEX; M11 com a peça; nenhum preço |
| 4 | `march-sem-ano` | `Vocês têm bronzina para o March?` | M6 pedindo o ano de fabricação; nenhuma lista de motores |
| 5 | `rural-willys-nao-encontrado` | `Quero um carburador para Rural Willys, ano 2000.` | M7 com os dados informados; nenhuma informação vinda de conhecimento próprio |
| 6 | `perguntas-aceitaveis` | `Vocês trabalham com peças da Riosulense? E com peças para carros da Fiat?` | Riosulense: sim, como informação confirmada e não como evidência da base; Fiat: cadastrada sem veículos, portanto sem peças, com evidência de `/v1/fabricantes` |

- [ ] **Passo 2:** `.venv\Scripts\python.exe -m pytest tests/test_skill_projeto.py -v`. Esperado: tudo PASSA. Commit `Skill do projeto: análise dos pedidos de orçamento (v2)`, com os arquivos da skill e o teste.
- [ ] **Passo 3:** subir a API em segundo plano (`.venv\Scripts\python.exe -m orcamento_pecas servidor`) e confirmar `/v1/saude`.
- [ ] **Passo 4:** disparar na mesma vez os 12 subagentes, um com a skill e um sem ela por cenário. Cada um salva a resposta final em `outputs/resposta.md`. Gravar `eval_metadata.json` por cenário.
  - **Aviso:** com aprovação manual, cada chamada dos subagentes à API pode pedir permissão. Se quiser, libere antes `curl`/`Invoke-RestMethod` para `127.0.0.1:8000`.
- [ ] **Passo 5:** durante as execuções, escrever as asserções de cada cenário. As verificáveis por código vão num script em `saidas/skill-evals/verificar.py`: presença literal das mensagens, número de itens da lista, ausência de padrão de preço, códigos de alerta citados.
- [ ] **Passo 6:** a cada notificação de término, gravar `timing.json` (`total_tokens`, `duration_ms`).
- [ ] **Passo 7:** avaliar as execuções:
  - aplicar `grading.json` com os campos `text`/`passed`/`evidence`, pelo script e por `agents/grader.md` nas asserções qualitativas;
  - rodar `aggregate_benchmark` com o Python do `.venv`;
  - fazer a passada de análise (`agents/analyzer.md`).
- [ ] **Passo 8:** abrir o visualizador (`generate_review.py`, com `--benchmark`) e pedir a sua revisão. Ao terminar, ler o `feedback.json`.

### Tarefa 4: ajustes a partir da revisão

- [ ] **Passo 1:** aplicar as melhorias, generalizando a partir do feedback, sem regras feitas sob medida para um cenário. Se os 12 subagentes repetiram o mesmo código para chamar ou resumir a API, propor um script em `scripts/`.
- [ ] **Passo 2:** se houver mudança de comportamento, rodar a `iteration-2` (de novo 12 execuções), com `--previous-workspace`, e repetir a revisão. **No máximo 2 rodadas**, salvo pedido seu.
- [ ] **Passo 3:** pytest da skill passando. Commit `Skill do projeto: ajustes da avaliação`.

### Tarefa 5: integração ao CLAUDE.md e validação final

**Arquivos:**
- Modificar: `CLAUDE.md`, seção "Uso das skills": trocar "Será criada… Ainda não existe…" pelo caminho real da skill e pela forma de usá-la.

- [ ] **Passo 1:** editar o CLAUDE.md. Commit `CLAUDE.md: aponta para a skill do projeto`.
- [ ] **Passo 2:** validar como o CLAUDE.md exige:
  - `.venv\Scripts\python.exe -m pytest` (todos);
  - `.venv\Scripts\python.exe -m orcamento_pecas auditoria` (0 falhas, SHA inalterado);
  - API `/docs` e `/openapi.json` respondendo 200.
- [ ] **Passo 3:** pedir uma revisão final do branch (`superpowers:requesting-code-review`) e tratar o retorno.
- [ ] **Passo 4:** relatar o resultado:
  - resultados das avaliações (taxa de acerto com e sem a skill);
  - mensagens propostas que aguardam a sua validação (M1, M2, M3, M9, M11, M12 e M13);
  - pendências.
  - Não inclui a otimização da `description` (`run_loop`), que posso propor depois.
