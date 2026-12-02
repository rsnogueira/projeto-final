# QtdProduto na API e validação da quantidade: plano de implementação

> **Para agentes:** sub-skill obrigatória: superpowers:executing-plans (execução nativa). Os passos usam caixas (`- [ ]`).

**Objetivo:** expor `PRODUTO.QtdProduto` na API como `quantidade_disponivel` e, no chatbot, conferir se o disponível atende à quantidade pedida.

**Arquitetura:**
- Na API, o campo entra no modelo `Produto`, com evidência, e todas as rotas de peças passam a devolvê-lo.
- No chatbot, a `Opcao` calcula o disponível do par, e os estados do pedido (`etapas.py`) validam a quantidade na inclusão e no ajuste. Um estado novo, `ACEITA_DISPONIVEL`, trata a oferta do disponível.

**Stack:** Python 3.13 (`.venv`), FastAPI, Pydantic e pytest.

**Desenho:** `docs/superpowers/specs/2026-12-01-estoque-qtdproduto-design.md`.

## Restrições globais

- O banco é aberto em `mode=ro`; nenhum código altera o `db_proj_final.db`.
- O chatbot só acessa a base pela API.
- Toda resposta sai do catálogo (`mensagens.py`), igual ao da skill e ao de `tests/test_skill_projeto.py`.
- Testes sem rede.
- Commits em português, com `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Pontos de atenção da revisão

1. **Mesma opção pedida duas vezes:** a segunda inclusão desconta o que já está no carrinho. Teste na Task 4.
2. **Quantidade vinda junto com o pedido** ("200 válvulas") acima do disponível: a M40 aparece depois da escolha. Teste na Task 4.
3. **Escolha direta de uma peça sem estoque:** M41 sem passar pela M27. Teste na Task 4.
4. **Ajuste que só cabe ao descontar o próprio item** (ex.: "item 1: 87" com o item 1 já com 2): é aceito. Teste na Task 4.
5. **Valor ausente** na API (`quantidade_disponivel.normalizado` nulo): conta como 0 e gera `[REVISÃO]`. Teste na Task 3.

---

### Task 1: catálogo M40 a M42

**Arquivos:**
- `chatbot_vendas/mensagens.py`;
- `.claude/skills/analise-pedido-orcamento/references/fluxo-e-mensagens.md`;
- `tests/chatbot/test_mensagens.py`;
- `tests/test_skill_projeto.py`.

**Interfaces:**
- `MENSAGENS["M40"]` a `MENSAGENS["M42"]`, com os textos do desenho;
- `formatar(..., disponivel: str = "", n: str = "", quantidade_anterior: str = "")`;
- `SEM_ESTOQUE = " — sem estoque"`.

- [ ] **Teste:**
  - o catálogo vai de M1 a M39;
  - `formatar("M40", disponivel="87", peca_escolhida="X")` → `"Temos 87 de X em estoque. Deseja essa quantidade?"`;
  - `formatar("M42", quantidade="100", peca_escolhida="X", n="1", quantidade_anterior="2")` → `"Não temos estoque para 100 de X. O item 1 continua com 2."`.
- [ ] RED → implementar → GREEN → commit "Catálogo: mensagens M40 a M42 (estoque)".

### Task 2: API com `quantidade_disponivel`

**Arquivos:**
- `catalogo_pecas/dados/repositorio.py` (`ESQUEMA` e `_SELECT_PECAS`);
- `catalogo_pecas/dominio/modelos.py` (`Produto`);
- `catalogo_pecas/servicos/pecas.py` (`montar_produto`);
- `catalogo_pecas/auditoria/verificacoes.py` (invariante `QtdProduto ≥ 0`);
- `tests/dados/base_teste.sql`.

**Interfaces:** `Produto.quantidade_disponivel: ValorRastreado[int]`, com a evidência `PRODUTO {CodigoProduto} QtdProduto`.

- [ ] **Testes:**
  - **unidade (base de teste):** o campo vem rastreado; um valor não inteiro vira `null` e gera `DADO_AUSENTE` com a coluna `QtdProduto`;
  - **auditoria:** o campo é conferido (os valores rastreados batem com a base), e um produto com `QtdProduto < 0` numa base de teste gera falha;
  - **`base_real`:** `GET /v1/pecas/1337` → 189 e `GET /v1/pecas/1338` → 0; `POST /v1/veiculos/pecas` traz o campo.
- [ ] RED → implementar → GREEN (suíte inteira) → commit "API: quantidade disponível (QtdProduto) nas peças".

### Task 3: disponível da opção e lista com "sem estoque"

**Arquivos:**
- `chatbot_vendas/realizar_pedido/busca_pecas.py`;
- `chatbot_vendas/realizar_pedido/etapas.py` (`_texto_opcoes`);
- `tests/chatbot/test_busca_pecas.py`.

**Interfaces:**
- `Opcao.disponivel() -> int`: o maior valor do par; um ausente conta 0;
- `Opcao.codigo_estoque() -> int`;
- `Opcao.estoque_ausente() -> bool`.

- [ ] **Teste:**
  - um par com 87 e 0 → 87, e o código é o de 87;
  - um par sem o campo → 0 e `estoque_ausente`.
- [ ] RED → implementar → GREEN → commit "Chatbot: disponível da opção de peça".

### Task 4: validação na conversa

**Arquivos:**
- `chatbot_vendas/realizar_pedido/etapas.py`;
- `chatbot_vendas/realizar_pedido/carrinho.py` (`para_json` com `estoque`);
- `chatbot_vendas/fluxo.py` (`_ESTADO_DA_CONVERSA` com `_oferta`);
- `tests/chatbot/test_fluxo_estoque.py` (novo, `base_real`).

**Interfaces:** estado `ACEITA_DISPONIVEL`; `ItemPedido` com `estoque: dict | None`.

- [ ] **Testes**, sobre o Livina 2013, "válvula": M26 com ADM (196) e ESC (87), as duas com estoque.
  - Q ≤ D: "2" e "2" → M39.
  - Q > D:
    - "2" e "100" → M40 (87); depois "sim" → M39 com 87;
    - "não" → M37.
  - "200 válvulas" já no pedido → depois de "2", M40.
  - Mesma opção duas vezes:
    - "2" e "80" → M39;
    - "e a válvula?" com "2" e "10" → M40 oferecendo 7.
  - Três inválidas na M40 → M37.
  - Ajuste:
    - "item 1: 100" → M42 e M30;
    - "item 1: 87" → M30 com 87.
  - Livina, "guia de válvula": a linha 1 traz "— sem estoque"; escolher 1 → M41 e M28.
  - Sentra, "bronzina biela std": escolha direta → [M10, M41, M28].
  - JSON: `itens[0].estoque` com o código e a evidência `QtdProduto`.
  - TXT: as `[INFORMATIVA]` de sem estoque, de aceitou e de recusou.
- [ ] RED → implementar → GREEN → commit "Chatbot: validação da quantidade disponível no pedido".

### Task 5: testes de conversa atuais

**Arquivos:** `tests/chatbot/test_fluxo_pedido.py`, `test_fluxo_listas.py`, `test_revisao_final.py` e outros que o `pytest` apontar.

- [ ] Rodar a suíte. Os cenários de caminho principal com bronzina (sem estoque) passam a usar peças com estoque (válvulas e guias do Livina, camisas e guias do Frontier Sprint), mantendo a intenção de cada teste. As listas com bronzinas ganham "— sem estoque" no texto esperado.
- [ ] GREEN (suíte inteira) → commit "Testes: conversas com peças em estoque".

### Task 6: documentação, CLAUDE.md e skill

- [ ] **Arquivos:**
  - `docs/api.md`, `dados.md`, `pendencias.md` (P21 resolvida; P22 nova) e `chatbot.md`;
  - CLAUDE.md: a linha de estoque da v3;
  - a skill: regra de estoque, `api-por-etapa.md` e `registro-sessao.md`.
- [ ] `pytest tests/test_skill_projeto.py` → commit "Docs e skill: estoque pela QtdProduto".

### Task 7: validação e revisão final

- [ ] `pytest` completo.
- [ ] API no ar: `/docs`, `/openapi.json` e `POST /v1/veiculos/pecas` com o campo novo.
- [ ] Auditoria: 0 falhas e o SHA-256 da base inalterado.
- [ ] Sessão roteirizada por HTTP, com TXT e JSON conferidos.
- [ ] Revisão final do branch (superpowers:requesting-code-review) e uma passada de correções com teste.
