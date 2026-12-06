# Ocultar peças sem preço na busca por veículo: plano de implementação

> **Para agentes:** sub-skill obrigatória: superpowers:executing-plans (execução nativa). Os passos usam caixas (`- [ ]`).

**Objetivo:** nas três buscas de peças por veículo da API, não exibir as peças com `PrecoProduto` nulo e registrar as ocultadas no alerta `PRODUTOS_SEM_PRECO_OCULTOS`. O chatbot leva o alerta ao TXT.

**Desenho:** `docs/superpowers/specs/2026-12-06-pecas-sem-preco-design.md`.

## Restrições globais

- Banco em `mode=ro`; nenhum código altera o `db_proj_final.db`.
- O chatbot só usa a API.
- Testes sem rede.
- Commits em português, com `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Pontos de atenção da revisão

1. **Filtro de `texto` com peça sem preço:** o alerta só lista as peças que apareceriam. Teste na Task 1.
2. **Paginação de `por_veiculo`:** o `total` e as páginas contam só as peças visíveis. Teste na Task 1.
3. **Veículo só com peças sem preço:** `PECAS_NAO_ENCONTRADAS` junto com o alerta informativo. Teste na Task 1.
4. **Detalhe de uma peça sem preço:** continua respondendo, com `PRECO_AUSENTE`. Teste na Task 1.
5. **TXT do chatbot:** traz a `[INFORMATIVA]` com os códigos ocultados. Teste na Task 2.

---

### Task 1: API, regra e alerta

**Arquivos:**
- `catalogo_pecas/servicos/pecas.py`;
- `catalogo_pecas/dominio/modelos.py` (`CodigoAlerta`);
- `catalogo_pecas/dominio/alertas.py`;
- `catalogo_pecas/api/rotas/pecas.py` (descrições);
- testes em `tests/unit/test_servico_pecas.py`, `tests/api/` e `tests/unit/test_auditoria_verificacoes.py`.

**Interface:** `CodigoAlerta.PRODUTOS_SEM_PRECO_OCULTOS`, severidade `info`, com uma evidência por peça ocultada (`PRODUTO {CodigoProduto} PrecoProduto = null`) e o contexto `codigos_produto`.

- [ ] **Testes:**
  - na base de teste, o veículo 35368: as bronzinas sem preço não aparecem, o alerta as lista e a peça com preço continua;
  - os casos de `texto` e de paginação;
  - um veículo só com peças sem preço;
  - o detalhe;
  - a auditoria confere o alerta;
  - na base real: Livina (15568) com 7 produtos e o alerta; Sentra com nenhuma peça.
- [ ] Ajustar os testes atuais de listagem que esperavam peças sem preço.
- [ ] RED → implementar → GREEN (suíte da API) → commit "API: peças sem preço fora da busca por veículo".

### Task 2: chatbot, `[INFORMATIVA]` das ocultadas

- [ ] **Teste** (`tests/chatbot/test_fluxo_estoque.py` ou novo): "válvula do Livina 2013" → o TXT traz `[INFORMATIVA] 11 peças sem preço ocultadas para NISSAN LIVINA…`, com os códigos.
- [ ] RED → implementar em `etapas._resposta_das_pecas` → GREEN → commit.

### Task 3: migração dos testes de conversa

- [ ] Suíte completa. Os cenários com bronzinas e outras peças sem preço passam a usar peças com preço, mantendo a intenção de cada teste; "bronzina" vira o caso de M29.
- [ ] GREEN (suíte inteira) → commit "Testes: conversas com peças com preço".

### Task 4: documentação, CLAUDE.md e skill

- [ ] **Arquivos:**
  - `docs/api.md`, `dados.md`, `pendencias.md` (P1, P4 e P22) e `chatbot.md`;
  - CLAUDE.md;
  - a skill: `api-por-etapa.md`, `fluxo-e-mensagens.md` e `registro-sessao.md`.
- [ ] `pytest tests/test_skill_projeto.py` → commit.

### Task 5: validação e revisão final

- [ ] `pytest` completo.
- [ ] API no ar: `POST /v1/veiculos/pecas [15568]` e `GET /v1/pecas/6809`.
- [ ] Auditoria: 0 falhas e o SHA-256 inalterado.
- [ ] Sessão roteirizada por HTTP.
- [ ] Revisão final do branch e uma passada de correções.
