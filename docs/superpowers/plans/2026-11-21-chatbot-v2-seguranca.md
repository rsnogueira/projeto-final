# Chatbot v2: correções de segurança e revisão final do branch

> **Para agentes:** SUB-SKILL OBRIGATÓRIA: usar `superpowers:executing-plans` (ou `superpowers:subagent-driven-development`) para executar este plano tarefa por tarefa. Os passos usam caixas de seleção (`- [ ]`).

**Objetivo:**
- fechar as lacunas de segurança encontradas na análise de 2026-11-21: chave no histórico, dados pessoais para a LLM, mensagem sem limite, caracteres de controle e esquema da URL;
- retomar a revisão final do branch `chatbot-v2`, que foi interrompida.

**Arquitetura:**
- **Na entrada da `Conversa`, antes de qualquer outra coisa:** a limpeza da entrada (sem caracteres de controle) e o limite de tamanho (M25).
- **Antes da LLM:** o mascaramento, ampliado em `conferencia.mascarar`.
- **Na configuração:** a URL da API passa a aceitar só `http` e `https`.
- **Documentação:** a chave é lida com `Read-Host`, e há uma seção de segurança.
- Nenhuma dependência nova.

**Stack:** Python 3.13 (`.venv`), pytest. Nada é instalado.

**Especificação:**
- a análise de segurança (resposta ao usuário em 2026-11-21) e as decisões dele: M25 para mensagem longa; mascaramento ampliado;
- `docs/superpowers/specs/2026-11-20-chatbot-v2-design.md`;
- a skill `.claude/skills/analise-pedido-orcamento/`;
- `CLAUDE.md`.

## Restrições globais

- Branch `chatbot-v2`, sem branch novo. Commits em português, terminando com `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. **Sem push nem merge sem pedido.**
- `LIMITE_MENSAGEM = 500` caracteres, contados depois da limpeza.
- M25 exata: `Sua mensagem é muito longa. Poderia resumi-la em até 500 caracteres?`
- Marcadores de mascaramento: `[NOME]`, `[TELEFONE]`, `[CPF]`, `[CNPJ]`, `[EMAIL]`.
- Ano (4 dígitos), cilindrada (`2.5`), válvulas (`16V`) e códigos de motor (`YD25ETI`) **nunca** são mascarados.
- O TXT grava a mensagem do usuário já limpa, sem caracteres de controle. O dado pessoal continua no TXT, que não é versionado: o mascaramento vale só para o que vai à LLM.
- Testes sem rede. Mudança na skill via `skill-creator`, como manda o CLAUDE.md.

## Pontos de atenção na revisão

Cada item tem o seu teste na tarefa dona do código:

1. **Fronteira do limite:** 500 caracteres passam e 501 viram M25, sem chamar a LLM. Teste `test_limite_exato` na Tarefa 3.
2. **Mensagem só com caracteres de controle:** fica vazia depois da limpeza e recebe M4, sem LLM. Teste `test_so_controle_vira_vazia` na Tarefa 2.
3. **Telefone com +55 e DDD** (`+55 (21) 98888-7777`): vira `[TELEFONE]`. Teste `test_telefone_internacional` na Tarefa 4.
4. **Dados do veículo intactos depois do mascaramento:** `Frontier 2008 YD25ETI 2.5 16V` passa igual. Teste `test_veiculo_intacto` na Tarefa 4.
5. **Esquema em maiúsculas** (`HTTP://127.0.0.1:8000`): aceito. Teste `test_esquema_sem_diferenciar_maiusculas` na Tarefa 5.

---

### Tarefa 0: preparação

- [ ] **Passo 1:** espaço de trabalho do plano (`sdd-workspace`) e registro de progresso. Esse registro fica na pasta do plano, ignorada pelo git, e aponta para o registro do plano anterior (`.superpowers/sdd/2026-11-21-chatbot-v2/progress.md`), que continua valendo.
- [ ] **Passo 2:** commit `Plano de segurança do chatbot v2`, só com este arquivo.

### Tarefa 1: skill e catálogo, M25

**Arquivos:**
- `tests/test_skill_projeto.py` (`MENSAGENS_FIXAS` ganha a M25);
- `.claude/skills/analise-pedido-orcamento/references/fluxo-e-mensagens.md`:
  - a M25 no catálogo;
  - a seção "Entrada do usuário", com limpeza, limite e mascaramento;
- `chatbot_pecas/mensagens.py` (M25);
- `tests/chatbot/test_mensagens.py` (catálogo de M1 a M25).

- [ ] **Passo 1 (RED):** M25 no `MENSAGENS_FIXAS` e `test_catalogo_igual_ao_da_skill` esperando M1 a M25. Rodar `.venv\Scripts\python.exe -m pytest tests/test_skill_projeto.py tests/chatbot/test_mensagens.py -q`. Esperado: falham os testes de catálogo.
- [ ] **Passo 2 (GREEN):** acrescentar a M25 à referência da skill e a `MENSAGENS`, e escrever a seção "Entrada do usuário". O mesmo comando passa. Commit `Skill do projeto: M25 e regras de entrada do usuário`.

### Tarefa 2: limpeza da entrada

**Arquivos:** criar `chatbot_pecas/entrada.py` e `tests/chatbot/test_entrada.py`; modificar `chatbot_pecas/fluxo.py` (`Conversa.responder`) e `chatbot_pecas/__main__.py`.

**Interfaces (produz):**
- `limpar_entrada(texto: str) -> str`:
  - remove os caracteres das categorias Unicode `Cc` (controle, inclusive ESC) e `Cf` (formato: BOM, U+200B, sobreposição bidirecional U+202E);
  - troca tabulação por espaço;
  - tira os espaços das pontas.

- [ ] **Passo 1 (RED):**
  - `test_remove_escape`: `"FRONT\x1b[31mIER"` vira `"FRONT[31mIER"`.
  - `test_remove_bom_e_bidi`: `"\ufeffAna\u202e"` vira `"Ana"`.
  - `test_so_controle_vira_vazia` (ponto de atenção 2): `limpar_entrada("\x1b\x07")` dá `""`; na conversa, isso resulta em [M4] sem chamar a LLM.
  - `test_txt_sem_controle` (`base_real`): depois de `responder("oi\x1b[2J")`, o TXT não contém `\x1b`.
- [ ] **Passo 2:** rodar `.venv\Scripts\python.exe -m pytest tests/chatbot/test_entrada.py -q`. Esperado: FALHA.
- [ ] **Passo 3:** implementar.
  - `Conversa.responder` limpa o texto **antes** de gravar no TXT e de processar.
  - O `lstrip("\ufeff")` do `__main__` sai, porque a limpeza já cobre o BOM. O `test_bom_da_entrada_removido` precisa continuar passando.
- [ ] **Passo 4 (GREEN):** `.venv\Scripts\python.exe -m pytest tests/chatbot -q` passa. Commit `Chatbot: limpeza de caracteres de controle na entrada`.

### Tarefa 3: limite de tamanho (M25)

**Arquivos:** modificar `chatbot_pecas/fluxo.py`; criar `tests/chatbot/test_fluxo_seguranca.py`.

**Interfaces (produz):** `fluxo.LIMITE_MENSAGEM = 500`.

Em `_processar`, antes de qualquer etapa, inclusive a identificação, uma mensagem com mais de 500 caracteres recebe a M25 e não chama a LLM. Com pergunta pendente (M6, M23, M8, M9 ou M18), isso conta como tentativa inválida: a resposta é a M25 e, na terceira seguida, o pedido se encerra (M20 ou M24).

- [ ] **Passo 1 (RED)** (`base_real`):
  - `test_limite_exato` (ponto de atenção 1): uma mensagem de 500 caracteres segue para a interpretação; uma de 501 vira [M25], sem chamada à LLM.
  - `test_longa_na_identificacao`: vira [M25] e o estado continua `IDENTIFICACAO`.
  - `test_tres_longas_na_lista_m20`: com a lista do Frontier 2008 pendente, três mensagens de 600 caracteres dão M25, M25 e [M20].
- [ ] **Passo 2:** rodar `.venv\Scripts\python.exe -m pytest tests/chatbot/test_fluxo_seguranca.py -q`. Esperado: FALHA.
- [ ] **Passo 3:** implementar. `_invalida` recebe a mensagem a devolver: a pergunta pendente, por padrão, ou a M25.
- [ ] **Passo 4 (GREEN):** os testes de `tests/chatbot` passam. Commit `Chatbot: limite de 500 caracteres por mensagem (M25)`.

### Tarefa 4: mascaramento ampliado

**Arquivos:** modificar `chatbot_pecas/conferencia.py` e `tests/chatbot/test_conferencia.py`; acrescentar um cenário em `tests/chatbot/test_fluxo_seguranca.py`.

**Interfaces:** a mesma assinatura, `mascarar(texto: str, nome: str | None, telefone: str | None) -> str`. As trocas seguem esta ordem:
1. CNPJ (`\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}`) vira `[CNPJ]`.
2. E-mail vira `[EMAIL]`.
3. CPF (`\d{3}\.?\d{3}\.?\d{3}-?\d{2}`) vira `[CPF]`.
4. O telefone cadastrado e qualquer sequência com cara de telefone (10 ou 11 dígitos, ou 12 a 13 começando com 55, com separadores `()-. +`) viram `[TELEFONE]`.
5. O nome completo cadastrado vira `[NOME]`.
6. Cada parte do nome cadastrado com 3 letras ou mais, como palavra inteira e sem diferenciar maiúsculas e acentos, vira `[NOME]`.

- [ ] **Passo 1 (RED):**
  - `test_nome_parcial`: `"sou a Ana, quero bronzina"` vira `"sou a [NOME], quero bronzina"`.
  - `test_sobrenome`: `"Exemplo aqui"` vira `"[NOME] aqui"`.
  - `test_cpf_formatado_e_sem_formato`: `"123.456.789-00"` e `"12345678900"` viram `[CPF]`.
  - `test_cnpj`: `"12.345.678/0001-90"` vira `[CNPJ]`.
  - `test_email`: `"ana@x.com"` vira `[EMAIL]`.
  - `test_telefone_internacional` (ponto de atenção 3): `"+55 (21) 98888-7777"` vira `[TELEFONE]`.
  - `test_veiculo_intacto` (ponto de atenção 4): `"bronzina do Frontier 2008 YD25ETI 2.5 16V"` não muda.
  - Na conversa: `test_cpf_nao_vai_para_llm` confere que o texto entregue ao interpretador falso não contém o CPF.
- [ ] **Passo 2:** rodar `.venv\Scripts\python.exe -m pytest tests/chatbot/test_conferencia.py tests/chatbot/test_fluxo_seguranca.py -q`. Esperado: FALHA.
- [ ] **Passo 3:** implementar.
- [ ] **Passo 4 (GREEN):** a suíte de `tests/chatbot` passa, inclusive `test_mascaramento`. Commit `Chatbot: mascaramento ampliado antes da LLM`.

### Tarefa 5: URL da API só com http ou https

**Arquivos:** modificar `chatbot_pecas/config.py` e `tests/chatbot/test_config.py`.

`carregar_configuracao` levanta `ConfiguracaoInvalida` quando o esquema de `ORCAMENTO_API_URL` não é `http` ou `https`, sem diferenciar maiúsculas, ou quando não há endereço.

- [ ] **Passo 1 (RED):**
  - `test_esquema_file_recusado` (`file:///C:/x`);
  - `test_esquema_ftp_recusado`;
  - `test_url_sem_host_recusada` (`http://`);
  - `test_esquema_sem_diferenciar_maiusculas` (ponto de atenção 5): `HTTP://127.0.0.1:8000` é aceito.
- [ ] **Passo 2:** rodar `.venv\Scripts\python.exe -m pytest tests/chatbot/test_config.py -q`. Esperado: FALHA.
- [ ] **Passo 3:** implementar com `urllib.parse.urlsplit`.
- [ ] **Passo 4 (GREEN):** os testes da tarefa passam. Commit `Chatbot: URL da API restrita a http e https`.

### Tarefa 6: chave fora do histórico e documentação de segurança

**Arquivos:** `docs/chatbot.md`, `docs/pendencias.md`.

- [ ] **Passo 1:** em `docs/chatbot.md`, trocar `$env:GEMINI_API_KEY = "<sua chave>"` por `$env:GEMINI_API_KEY = Read-Host "Chave do Gemini"`, explicando que assim o valor não vai para o histórico do PowerShell. Acrescentar:
  - se a chave já foi digitada direto na linha de comando, revogá-la e gerar outra.
- [ ] **Passo 2:** em `docs/chatbot.md`, criar a seção **Segurança**:
  - as proteções existentes: a LLM sem ferramentas, a saída validada, as respostas só do catálogo, a conferência contra o texto do usuário, o isolamento do banco, o modo somente leitura, o SQL parametrizado, o bind em `127.0.0.1`, a chave e os dados pessoais;
  - as novas: limpeza da entrada, limite de 500 caracteres, mascaramento ampliado e esquema da URL;
  - o que continua sob responsabilidade do operador.
- [ ] **Passo 3:** em `docs/pendencias.md`, criar:
  - **P18** (decisão do usuário): por quanto tempo os TXT com nome e telefone ficam guardados (LGPD);
  - **P19** (decisão do usuário): conferir os termos de uso de dados do plano do Gemini, porque no gratuito o conteúdo pode ser usado para melhorar os produtos;
  - **P20** (v3): autenticação da API antes de expô-la fora de `127.0.0.1`.
- [ ] **Passo 4:** commit `Docs: chave fora do histórico, seção de segurança e pendências P18 a P20`.

### Tarefa 7: validação e revisão final do branch

- [ ] **Passo 1:** a Validação do CLAUDE.md:
  - `pytest` completo;
  - API com `/docs` e `/openapi.json`;
  - `auditoria`, com 0 falhas e SHA-256 `8a700b84124cefe12332e115d73da458f29082d57d627f5c5b0b8064b9d7cd2a` inalterado;
  - teste de fumaça do terminal real: sem chave dá código 1; identificação e `sair` gravam o TXT; um CPF digitado não chega à LLM, conferido com um interpretador falso.
- [ ] **Passo 2:** revisão final do branch inteiro (`b5db357..HEAD`), com um revisor novo no modelo opus.
  - Ele recebe os pontos de atenção dos dois planos, um foco extra em segurança (injeção de prompt, dados pessoais, chave, acesso ao banco) e as decisões registradas nos dois arquivos de progresso.
  - É a revisão que ficou interrompida.
- [ ] **Passo 3:** um único passo de correções para os achados Críticos e Importantes, cada um com teste RED→GREEN e a suíte verde. Os menores ficam registrados.
- [ ] **Passo 4:** relatório final: decisões tomadas, menores adiados e a pendência da sessão manual com o Gemini real. Depois, `superpowers:finishing-a-development-branch`; a integração é decisão do usuário.
