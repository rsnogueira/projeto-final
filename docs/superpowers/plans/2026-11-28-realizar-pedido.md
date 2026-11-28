# Fase realizar_pedido: plano de implementação

> **Para agentes:** sub-skill obrigatória: superpowers:executing-plans (execução nativa, escolhida pelo usuário). Os passos usam caixas (`- [ ]`) para acompanhamento.

**Objetivo:** depois da M10, o chatbot busca as peças do veículo na API, conduz a escolha, a quantidade e a validação do pedido sem preço, e grava o pedido confirmado em JSON.

**Arquitetura:**
- A busca e a seleção são funções puras em `chatbot_vendas/realizar_pedido/busca_pecas.py`.
- O carrinho, o texto da M30 e o JSON ficam em `carrinho.py`.
- Os estados do pedido ficam num mixin (`etapas.py`) que a `Conversa` (`fluxo.py`) herda.
- O estado novo entra na transação por rodada (`_ESTADO_DA_CONVERSA`).

**Stack:** Python 3.13 (`.venv`), Pydantic, google-genai (só na interpretação), pytest, FastAPI TestClient nos testes.

**Desenho:** `docs/superpowers/specs/2026-11-28-realizar-pedido-design.md`. Leia os dois antes de começar.

## Restrições globais

- Só o interpretador do `.venv`: `.venv\Scripts\python.exe`. Nenhuma dependência nova.
- O chatbot acessa a base só pela API e não importa `sqlite3` nem `catalogo_pecas` (`tests/test_isolamento_llm.py`).
- Toda resposta sai do catálogo (`mensagens.py`), que é igual ao da skill (`references/fluxo-e-mensagens.md`) e ao de `tests/test_skill_projeto.py`.
- Valores apresentados vêm da API. Da LLM, só entra o trecho literal do texto do usuário (`conferencia.trecho_no_texto`).
- O JSON é gravado em UTF-8, com `ensure_ascii=False`, sem nome nem telefone.
- Testes sem rede: LLM simulada (`InterpretadorFalso`) e API em processo (`transporte_api`). Os de base real levam `pytestmark = pytest.mark.base_real`.
- Mensagens de commit em português, curtas, com a linha `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Pontos de atenção da revisão

1. **Quantidade com unidade ou por extenso** ("2 unidades", "duas"): deve valer como 2. Teste na Tarefa 4.
2. **Número fora da lista de peças** ("9" com 5 opções): repete a lista e conta tentativa. Teste na Tarefa 6.
3. **Quantidade 0 ou 1000:** M33, sem incluir a peça. Teste na Tarefa 6.
4. **Sessão encerrada com o carrinho cheio e sem confirmar:**
   - nenhum JSON é gravado;
   - o TXT traz `[INFORMATIVA] pedido não confirmado` com os itens.
   
   Teste na Tarefa 6.
5. **API fora do ar na busca de peças:** M22, e a rodada é desfeita (o carrinho e o estado continuam como antes). Teste na Tarefa 6.

---

### Tarefa 1: catálogo M26 a M39 (skill, `mensagens.py` e testes do catálogo)

**Arquivos:**
- Modificar: `.claude/skills/analise-pedido-orcamento/references/fluxo-e-mensagens.md` (via `skill-creator:skill-creator`): linhas M26 a M39 na tabela do catálogo, a M11 marcada como "v2, sem uso a partir da v3", e uma nota em "Como montar os textos" para `{peça escolhida}`, `{quantidade}` e `{itens}`.
- Modificar: `chatbot_vendas/mensagens.py`, `tests/chatbot/test_mensagens.py` e `tests/test_skill_projeto.py` (cópia do catálogo).

**Interfaces:**
- Produz `MENSAGENS["M26"]` a `MENSAGENS["M39"]`, com os textos exatos da tabela do desenho. A M30 é `"Confira o seu pedido:\n{itens}\nConfirma o pedido?"`.
- Produz `formatar(codigo, *, ..., peca_escolhida: str = "", quantidade: str = "", itens: str = "")` com os marcadores `{peça escolhida}`, `{quantidade}` e `{itens}`.
- Produz `ITEM_PEDIDO = "Item {n}, {veículo}, {peça}, quantidade {quantidade}"`.

- [ ] **Passo 1:** testes que falham.
  - `test_catalogo_igual_ao_da_skill` passa a esperar `[f"M{i}" for i in range(1, 40)]`.
  - Novo `test_formatar_mensagens_do_pedido`:
    - `formatar("M27", peca_escolhida="BRONZINA X (55.1)")` → `"Qual a quantidade de BRONZINA X (55.1)?"`;
    - `formatar("M29", peca="bronzina", dados_do_veiculo="NISSAN LIVINA, 2013")` → `"Não encontramos bronzina para NISSAN LIVINA, 2013."`;
    - `formatar("M39", peca_escolhida="ANEL Y (58.2)", quantidade="4")` → `"Incluído no pedido: ANEL Y (58.2), quantidade 4."`;
    - `formatar("M30", itens="Item 1, V, P, quantidade 2")` → `"Confira o seu pedido:\nItem 1, V, P, quantidade 2\nConfirma o pedido?"`.
  - Em `tests/test_skill_projeto.py`, as entradas M26 a M39 entram no dicionário copiado.
- [ ] **Passo 2:** `.venv\Scripts\python.exe -m pytest tests/chatbot/test_mensagens.py tests/test_skill_projeto.py -q`. Esperado: FALHA.
- [ ] **Passo 3:** editar a skill (via skill-creator), `mensagens.py` e o docstring "M1 a M39".
- [ ] **Passo 4:** a mesma execução do passo 2. Esperado: PASSA.
- [ ] **Passo 5:** commit "Catálogo: mensagens M26 a M39 da fase realizar_pedido".

### Tarefa 2: cliente da API com POST

**Arquivos:**
- Modificar: `chatbot_vendas/api.py` e `tests/chatbot/conftest.py` (`TransporteTestClient`, `transporte_falho`).
- Modificar: `tests/chatbot/test_revisao_final.py` (`TransporteControlado.__call__`).
- Teste: `tests/chatbot/test_api.py`.

**Interfaces:**
- Produz `Transporte = Callable[[str, Mapping[str, str | int], Any | None], tuple[int, Any]]`. O terceiro argumento é o corpo JSON: com corpo é POST, com `None` é GET.
- Produz `ClienteApi.pecas(codigos_aplicacao: list[int]) -> dict[str, Any]`, que faz `POST /v1/veiculos/pecas` com `{"codigos_aplicacao": codigos}`. Status ≥ 400 ou corpo que não é objeto levantam `FalhaTecnica`.
- `transporte_urllib` envia `Content-Type: application/json` e o corpo em UTF-8 no POST.

- [ ] **Passo 1:** testes que falham.
  - `test_pecas_faz_post_com_os_codigos` (transporte falso grava `(caminho, parametros, corpo)`): `ClienteApi(t).pecas([34568, 34569])` chama `("/v1/veiculos/pecas", {}, {"codigos_aplicacao": [34568, 34569]})`.
  - `test_get_sem_corpo`: `saude()` chama com corpo `None`.
  - `test_transporte_urllib_post` (servidor HTTP local de teste, como os testes atuais do urllib, se houver; senão, `monkeypatch` de `urllib.request.urlopen`): a requisição tem método POST, o cabeçalho JSON e o corpo esperado.
  - `base_real`: `test_pecas_do_sentra_pela_api` com `ClienteApi(transporte_api).pecas([34568, 34569, 34570])` devolve 10 produtos.
- [ ] **Passo 2:** `pytest tests/chatbot/test_api.py -q`. Esperado: FALHA.
- [ ] **Passo 3:** implementar. A fixture usa `cliente.post(caminho, json=corpo)` quando há corpo e grava as respostas do mesmo jeito.
- [ ] **Passo 4:** `pytest tests/chatbot -q`. Esperado: PASSA.
- [ ] **Passo 5:** commit "Chatbot: cliente da API com POST de peças".

### Tarefa 3: busca e seleção de peças

**Arquivos:**
- Criar: `chatbot_vendas/realizar_pedido/__init__.py` (docstring com a árvore das fases) e `chatbot_vendas/realizar_pedido/busca_pecas.py`.
- Teste: `tests/chatbot/test_busca_pecas.py`, com unidades sobre produtos sintéticos e cenários `base_real` da tabela do desenho.

**Interfaces:**
- `palavras(texto: str) -> list[str]`: normaliza, separa, troca `.` por `,` nos números, aplica `singularizar` e tira as palavras vazias do desenho.
- `@dataclass(frozen=True) class Opcao`, com `descricao: str`, `numero: str` e `produtos: tuple[dict, ...]`, e o método `texto() -> str`, que devolve `f"{descricao} ({numero})"`.
- `agrupar_pares(produtos: list[dict]) -> list[Opcao]`:
  - a chave é (`descricao.normalizado`, número sem o prefixo `#NAC_`);
  - mantém a ordem da primeira aparição;
  - `numero` é o do produto sem `#NAC_`, ou o próprio, se não houver par.
- `@dataclass(frozen=True) class Selecao`, com `opcoes: list[Opcao]` e `exato: bool`.
- `selecionar(peca: str, produtos: list[dict]) -> Selecao`: aplica a regra de tipo, detalhe e exato do desenho, sobre os produtos, e devolve as opções agrupadas.
- `refinar(texto: str, opcoes: list[Opcao]) -> list[Opcao]`: as opções com o maior número de palavras do texto na descrição, desde que esse número seja pelo menos 1; senão, `[]`.

- [ ] **Passo 1:** testes que falham.
  - `palavras("Bronzinas de biela +0,25")` → `["BRONZINA", "BIELA", "0,25"]`;
  - `palavras("jogo de anéis 0.50")` → `["ANEL", "0,50"]`;
  - `agrupar_pares`: os produtos `55.386.007` e `#NAC_55.386.007` com a mesma descrição viram 1 opção com 2 produtos e o número `55.386.007`.
  - `selecionar`, sintético:
    - com grupos `VALVULAS PARA MOTOR` e `GUIAS DE VALVULA`, "válvula" fica só com as válvulas (`exato=True`);
    - "guia de válvula" fica só com as guias;
    - "comando de válvulas", com os grupos `EIXOS DE COMANDO` e `VALVULAS PARA MOTOR`, fica só com os eixos (`exato=False`);
    - "pneu" dá `opcoes == []`.
  - `refinar("biela std", opcoes_sentra)` → 1 opção, `55.386.007`.
  - `base_real` (produtos de `ClienteApi.pecas`):
    - Sentra [34568, 34569, 34570] "bronzina": 5 opções, `exato`;
    - "bronzina biela std": 1 opção, `exato`;
    - Frontier [13823, 13824, 13979, 35368, 35369] "bronzina de biela": 3 opções de mancal, não exato;
    - Livina [15568]:
      - "pistão": 3 opções de anel, não exato;
      - "bronzina": `[]`;
    - Kicks (os 12 códigos) "válvula": 4 opções (guias e sedes), não exato.
- [ ] **Passo 2:** `pytest tests/chatbot/test_busca_pecas.py -q`. Esperado: FALHA (módulo inexistente).
- [ ] **Passo 3:** implementar.
- [ ] **Passo 4:** a mesma execução do passo 2. Esperado: PASSA.
- [ ] **Passo 5:** commit "Chatbot: busca e seleção de peças (realizar_pedido)".

### Tarefa 4: carrinho, quantidade, ajustes e JSON

**Arquivos:**
- Criar: `chatbot_vendas/realizar_pedido/carrinho.py`.
- Teste: `tests/chatbot/test_carrinho.py`.

**Interfaces:**
- `interpretar_quantidade(texto: str) -> int | None`:
  - aceita "2", "2 unidades", "duas peças", "quero 3", "dez" e devolve o inteiro, mesmo fora de 1 a 999;
  - devolve `None` quando o texto não é uma quantidade.
- `QUANTIDADE_MAXIMA = 999`.
- `interpretar_ajustes(texto: str) -> list[tuple[str, int, int | None]] | None`:
  - "tirar o 2", "remover item 2", "tira o 2" → `("remover", 2, None)`;
  - "item 1: 4", "item 1 4", "item 1 quantidade 4" → `("alterar", 1, 4)`;
  - vários comandos na mesma mensagem viram vários itens;
  - texto sem comando → `None`.
- `@dataclass class ItemPedido`, com `veiculo: dict`, `peca_solicitada: str`, `opcao: Opcao`, `quantidade: int` e `alertas: list[dict]`.
- `@dataclass class Carrinho`, com `itens: list[ItemPedido]` e os métodos:
  - `adicionar(item) -> None`;
  - `aplicar(ajustes) -> bool`: `False` se algum item não existir ou a quantidade estiver fora de 1 a 999, e aí nada muda;
  - `linhas() -> list[str]`, no formato de `ITEM_PEDIDO`;
  - `vazio` (propriedade);
  - `para_json(sessao: str, numero: int, confirmado_em: str) -> dict`, com a estrutura do desenho.
- `alertas_dos_produtos(resposta: dict, codigos: list[int]) -> list[dict]`: os alertas da resposta cujo `contexto.codigos_produto` ou `contexto.grupos_duplicidade` contém um dos códigos. Cada alerta sai com `codigo`, `severidade`, `mensagem` e `codigos_produto`.

- [ ] **Passo 1:** testes que falham.
  - `interpretar_quantidade`:
    - "2" → 2; "2 unidades" → 2; "duas" → 2; "Quero 3 peças" → 3;
    - "0" → 0; "1000" → 1000;
    - "a de biela" → None.
  - `interpretar_ajustes`:
    - "tirar o 2 e item 1: 4" → `[("remover", 2, None), ("alterar", 1, 4)]`;
    - "oi" → None.
  - `Carrinho.aplicar`:
    - com 2 itens, "remover 1" deixa 1, renumerado;
    - "alterar 5" devolve `False` e não muda nada;
    - "alterar 1 para 0" devolve `False`.
  - `para_json`:
    - os dois `codigos_produto` do par;
    - `quantidade` e `origem_quantidade`;
    - nenhuma chave `nome` ou `telefone` (busca recursiva);
    - `revisao_humana` verdadeira quando há um alerta com severidade `revisao`;
    - `json.dumps(..., ensure_ascii=False)` preserva os acentos.
  - `alertas_dos_produtos`: sobre uma resposta sintética com `PRECO_AUSENTE` (`codigos_produto=[6809]`) e `POSSIVEL_PRODUTO_DUPLICADO` (`grupos_duplicidade=[[6809, 11837]]`), o código 11837 traz só o de duplicidade.
- [ ] **Passo 2:** `pytest tests/chatbot/test_carrinho.py -q`. Esperado: FALHA.
- [ ] **Passo 3:** implementar.
- [ ] **Passo 4:** a mesma execução do passo 2. Esperado: PASSA.
- [ ] **Passo 5:** commit "Chatbot: carrinho, quantidades, ajustes e JSON do pedido".

### Tarefa 5: interpretação com quantidade (`PecaPedida`)

**Arquivos:**
- Modificar: `chatbot_vendas/interpretacao.py` (`PecaPedida`, esquema e `PROMPT_SISTEMA`).
- Modificar: `chatbot_vendas/fluxo.py`: `_conferir` confere `nome` e `quantidade`, `Pedido.pecas: list[PecaPedida]` e `contexto()` só com os nomes.
- Modificar: `tests/chatbot/apoio_chatbot.py`: `veic` e `interp` aceitam `str` ou `PecaPedida`, e a `str` vira `PecaPedida(nome=s, quantidade=None)`.
- Modificar: `tests/chatbot/test_interpretacao.py`.

**Interfaces:**
- `class PecaPedida(BaseModel)`, com `nome: str` e `quantidade: str | None`.
- `VeiculoPedido.pecas: list[PecaPedida]` e `Interpretacao.pecas_gerais: list[PecaPedida]`.
- No prompt: "Peças: cada peça com o nome como escrito e a quantidade, se o usuário disser ("2 bronzinas" → nome "bronzinas", quantidade "2"); sem quantidade, null."
- `_conferir` mantém a quantidade só se `aparece_no_texto(quantidade, texto)`.

- [ ] **Passo 1:** testes que falham.
  - `test_interpretacao`: `_interpretacao()` com `PecaPedida(nome="bronzina", quantidade=None)`; `test_prompt_pede_quantidade` (o texto `quantidade` está no `PROMPT_SISTEMA`).
  - Em `tests/chatbot/test_conferencia.py`, um teste da `Conversa._conferir`: com o texto "2 bronzinas", a quantidade "2" fica; com o texto "bronzinas", a quantidade "2" vira None.
- [ ] **Passo 2:** `pytest tests/chatbot -q`. Esperado: FALHA nos novos.
- [ ] **Passo 3:** implementar. Nos usos atuais de `pecas` em `fluxo.py` (`_reaproveitar_veiculo`, `_encontrado`), usar `p.nome`. O comportamento da M11 não muda nesta tarefa.
- [ ] **Passo 4:** `pytest tests/chatbot -q`. Esperado: PASSA (o comportamento atual, M11 incluída, continua).
- [ ] **Passo 5:** commit "Chatbot: interpretação com quantidade por peça".

### Tarefa 6: estados do pedido na conversa

**Arquivos:**
- Criar: `chatbot_vendas/realizar_pedido/etapas.py`, com `class EtapasPedido`, o mixin dos estados `ESCOLHA_PECA`, `QUANTIDADE`, `MAIS_PECAS`, `VALIDACAO` e `AJUSTE`.
- Modificar: `chatbot_vendas/fluxo.py`:
  - `Conversa(EtapasPedido)`;
  - `_encontrado` passa a M10 para `_iniciar_pecas`;
  - `_reaproveitar_veiculo` busca as peças;
  - `_concluir` acrescenta a M35;
  - `_desistir` despacha os estados do pedido;
  - `_processar` resolve os estados do pedido;
  - `encerrar` registra o pedido aberto;
  - `_ESTADO_DA_CONVERSA` ganha os atributos novos;
  - `_busca` guarda `modelo` e `fabricante` para a consulta sem combustível.
- Modificar: `chatbot_vendas/pendencias.py`: a categoria `PEÇA NÃO ENCONTRADA`.
- Modificar: os testes atuais que esperam a M11 depois da M10 (`test_fluxo_basico.py`, `test_fluxo_listas.py`, `test_revisao_final.py` e outros que o `pytest` apontar). Agora eles esperam a M10 seguida da primeira mensagem do pedido para aquele veículo e aquela peça.
- Teste novo: `tests/chatbot/test_fluxo_pedido.py` (`base_real`).

**Interfaces:**
- Consome as Tarefas 1 a 5.
- Atributos novos da `Conversa` (todos no `_ESTADO_DA_CONVERSA`):
  - `_veiculo: dict | None` (o veículo do JSON);
  - `_fila_pecas: list[PecaPedida]`;
  - `_peca: PecaPedida | None`;
  - `_opcoes: list[Opcao]`;
  - `_aproximado: bool`;
  - `_escolhida: Opcao | None`;
  - `_carrinho: Carrinho`;
  - `_pedidos_gravados: int`;
  - `_pecas_por_aplicacoes: dict[tuple[int, ...], dict]`.
- `_ultimo` ganha a chave `"veiculo"`.
- Arquivo do pedido: `registro.caminho.with_name(f"{registro.caminho.stem}_pedido_{k}.json")`.

- [ ] **Passo 1:** testes de conversa que falham. Mensagens exatas e base real; IDENTIFICACAO já consumida.
  - **Sentra 2016, "bronzina do Sentra 2016":**
    - `[M10, M26 com 5 linhas]` → "1" → `[M27]` → "2" → `[M39, M28]` → "não" → `[M30 com 1 item]` → "sim" → `[M31]`;
    - existe o arquivo `21112026_chat_1_pedido_1.json` (data do relógio fixo dos testes), com 1 item, quantidade 2 e 2 `codigos_produto`;
    - `conferir_revisao_no_txt` passa.
  - **"bronzina biela std do Sentra 2016":** `[M10, M27]` com `BRONZINA BIELA NISSAN 1.8 16V / 2.0 16V MR18DE STD (55.386.007)`.
  - **"2 bronzinas e 4 anéis do Frontier 2008 YD25ETI"**, depois da M8 com "6" quando houver mais de um compatível (o teste aceita o caminho real):
    - M26 de bronzina → "3" → M39 com quantidade 2;
    - em seguida, M26 de anel → "2" → M39 com quantidade 4;
    - por fim, M28.
  - **"bronzina de biela" no Frontier YD25ETI:** M34 com 3 linhas de mancal.
  - **Livina 2013:**
    - "bronzina" → `[M10, M29, M28]`;
    - "pistão" → M34;
    - o TXT tem `[PEÇA NÃO ENCONTRADA] bronzina: ...`.
  - **"bronzina do Kicks 2018 gasolina":** M26 com as 2 bronzinas de biela HR16DE, e o TXT tem a `[INFORMATIVA]` do combustível conflitante.
  - **Fila no meio:** "bronzina e anel do Livina 2013" → `[M10, M29, M26 de anel]`.
  - **Troca de veículo:**
    - depois de um item do Sentra, na M28, "e a bronzina do Kicks 2018" → M9 → "1" → M10 do Kicks...;
    - fechado o pedido, a M30 tem os 2 itens, de veículos diferentes;
    - variante: o novo veículo termina em M7 ("bronzina do Tiida 2010") → `[M7, M35]`.
  - **Ajustes:**
    - M30 → "não" → M32 → "item 1: 4" → M30 com quantidade 4;
    - "tirar o 1" com 1 item → M36.
  - **Três inválidas** (com mensagens do roteiro como `interp("outra")`):
    - ESCOLHA_PECA → M37 e segue;
    - QUANTIDADE → M33, M33 e depois M37;
    - MAIS_PECAS → M30 (carrinho cheio) ou M36;
    - VALIDACAO → M38;
    - AJUSTE → M30.
  - **Pontos de atenção:**
    - "9" na lista de 5 opções: repete a lista;
    - quantidade "0": M33;
    - "duas unidades": M39 com quantidade 2;
    - encerrar com itens sem confirmar: nenhum `*_pedido_*.json` e `[INFORMATIVA] pedido não confirmado` no TXT;
    - falha da API no POST (`TransporteControlado`): M22, o estado é restaurado, e a mensagem repetida depois funciona.
  - **Segundo pedido na sessão:** depois da M31, "e o anel?" mostra uma lista no mesmo veículo, e a confirmação grava `_pedido_2.json`.
  - **Pergunta aceitável no meio:** em QUANTIDADE, "vocês trabalham com Riosulense?" → `["Sim. " + M13, M27]`, sem contar tentativa.
- [ ] **Passo 2:** `pytest tests/chatbot/test_fluxo_pedido.py -q`. Esperado: FALHA.
- [ ] **Passo 3:** implementar, seguindo a tabela de estados do desenho. Detalhes que o desenho fixa:
  - a M29 no meio da fila não para;
  - as pendências `[AMBIGUIDADE]` registram a escolha;
  - a `[INFORMATIVA] pedido {k} confirmado: {arquivo}` entra no TXT.
- [ ] **Passo 4:** `pytest -q` (suíte inteira). Esperado: PASSA, depois de ajustados os testes atuais que esperavam a M11.
- [ ] **Passo 5:** commit "Chatbot: estados do pedido (escolha, quantidade, validação e ajuste)".

### Tarefa 7: skill, documentação e CLAUDE.md

**Arquivos:**
- Modificar a skill (via skill-creator):
  - `SKILL.md`: etapa de busca de peças e pedido;
  - `references/fluxo-e-mensagens.md`: seção "Fase realizar_pedido", com a regra de seleção, os estados, as tentativas e o "Depois de um veículo concluído" atualizado;
  - `references/registro-sessao.md`: as categorias novas e o JSON do pedido;
  - `references/api-por-etapa.md`: a rota `POST /v1/veiculos/pecas`.
- Modificar:
  - `docs/chatbot.md`: v3, o fluxo do pedido, o JSON, o mapa do código com `realizar_pedido/` e as 5 rotas;
  - `docs/pendencias.md`: P3 e P4, com a exibição decidida (sem preço; uma linha por par);
  - `CLAUDE.md`: mapa do código.
- Teste: `tests/test_skill_projeto.py` (referências citadas e mensagens).

- [ ] **Passo 1:** `pytest tests/test_skill_projeto.py -q` depois das edições. Esperado: PASSA.
- [ ] **Passo 2:** commit "Docs e skill: fase realizar_pedido".

### Tarefa 8: validação e revisão final

- [ ] **Passo 1:** `pytest` completo, com a saída real.
- [ ] **Passo 2:** API com Uvicorn: `/docs`, `/openapi.json` e um `POST /v1/veiculos/pecas` com os códigos do Sentra.
- [ ] **Passo 3:** `python -m catalogo_pecas auditoria`: 0 falhas e o SHA-256 `8a700b84…cd2a`.
- [ ] **Passo 4:** conferência de um TXT e de um JSON gerados pelos testes:
  - os nomes dos arquivos;
  - hora e autor em cada linha;
  - a seção de pendências;
  - o JSON sem dados pessoais e com evidência em cada valor.
- [ ] **Passo 5:** revisão do branch (superpowers:requesting-code-review). Os achados válidos são corrigidos com teste.
- [ ] **Passo 6:** relatório ao usuário. A sessão com o Gemini real fica pendente, para o usuário executar.
