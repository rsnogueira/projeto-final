# Ocultar peças sem preço na busca por veículo

## Contexto

Requisito do usuário (2026-12-06): na busca de produtos vinculados a uma aplicação, produtos com `PrecoProduto` nulo não devem ser exibidos, "uma vez que eles nunca estiveram no estoque".

**Fatos da base**, consultada em `mode=ro`:
- das 182 peças ligadas a veículos, 51 têm preço e 131 não. Entre as sem preço estão todos os 91 `#NAC_`, e nenhuma tem `QtdProduto` > 0, o que confirma a premissa do usuário;
- só 47 das 131 aplicações ficam com alguma peça visível;
- nenhuma bronzina tem preço. Ficam guias (19), válvulas (12), sedes (8), camisas (5), anéis (2), eixos de comando (2), molas (2) e balancim (1);
- nas listagens, somem os pares `#NAC_`, o `POSSIVEL_PRODUTO_DUPLICADO` e o `PRECO_AUSENTE`.

## Decisões do usuário (2026-12-06)

1. **A regra fica na API**, nas três buscas de peças por veículo:
   - `POST /v1/veiculos/pecas`;
   - `GET /v1/veiculos/{codigo_aplicacao}/pecas`;
   - `GET /v1/pecas` por veículo ou motor.
   
   O detalhe `GET /v1/pecas/{codigo_produto}` continua mostrando qualquer peça.
2. **Nada é ocultado em silêncio:** a resposta traz o alerta `PRODUTOS_SEM_PRECO_OCULTOS` (severidade `info`), com os códigos ocultados e a evidência (`PRODUTO {CodigoProduto} PrecoProduto = null`). O chatbot registra esse alerta no TXT como `[INFORMATIVA]`.
3. **A regra é fixa**, sem parâmetro para incluir as peças sem preço. A equipe vê qualquer peça pelo detalhe e pela auditoria da base, que continua percorrendo todas as peças vinculadas.

## Desenho

### API (`catalogo_pecas`)

- **`servicos/pecas.py` (`_produtos_das_linhas`):** separa as linhas cujo `PrecoProduto` **original** é nulo. Só o NULL da base conta; um preço não numérico continua com `PRECO_AUSENTE`, que é escolha minha.
  - A separação vale depois do filtro de `texto`. O filtro de `grupo` já está no SQL. Assim, o alerta só lista peças que apareceriam.
  - Devolve as peças visíveis e as ocultadas.
- **`da_aplicacao`, `da_aplicacoes` e `por_veiculo`:**
  - usam só as peças visíveis: `total`, paginação, `alertas_duplicidade` e `_alertas_dos_produtos`;
  - acrescentam o alerta `PRODUTOS_SEM_PRECO_OCULTOS` quando há peça ocultada;
  - quando todas as peças do veículo forem ocultadas, o `PECAS_NAO_ENCONTRADAS` (revisão) continua sendo emitido, como hoje, e o alerta informativo explica o motivo (escolha minha).
- **`dominio/modelos.py` e `dominio/alertas.py`:** código novo `PRODUTOS_SEM_PRECO_OCULTOS`, severidade `info`, com a mensagem "Peças vinculadas sem preço na base (PrecoProduto nulo) não são exibidas: nunca estiveram no estoque." e o contexto `codigos_produto`.
- **Sem mudança:** o detalhe `obter`, a auditoria da base (`auditar_base`, sobre todas as peças vinculadas) e o `ESQUEMA` (`PrecoProduto` já é permitido; a auditoria confere as evidências do alerta novo).
- **Swagger:** as descrições das três rotas mencionam a regra.

### Chatbot (`chatbot_vendas`)

- **`realizar_pedido/etapas.py` (`_resposta_das_pecas`):** quando a resposta traz `PRODUTOS_SEM_PRECO_OCULTOS`, registra `[INFORMATIVA] {n} peças sem preço ocultadas para {veículo}: {códigos}`.
- **Fluxo:** nada muda. As peças sem preço simplesmente não chegam. A lógica de pares `#NAC_` fica inofensiva, porque hoje todo `#NAC_` é ocultado. "Bronzina de qualquer veículo" passa a dar M29.

### Testes

- **API, na base de teste:**
  - um veículo com uma peça com preço e uma sem preço: só a com preço aparece, o alerta lista a outra e o `total` conta 1;
  - um veículo só com peças sem preço: lista vazia, `PECAS_NAO_ENCONTRADAS` e o alerta informativo;
  - o detalhe da peça sem preço continua respondendo;
  - a auditoria confere a evidência do alerta;
  - os testes atuais de listagem que dependiam de peças sem preço (`PRECO_AUSENTE` e duplicidade nas listagens) passam a esperar a regra nova. A cobertura de `PRECO_AUSENTE` fica no detalhe.
- **API, na base real:**
  - Livina 2013 (15568): 18 → 7 produtos (só os sem `#NAC_` com preço), com alerta;
  - Sentra 2016: nenhuma peça, `PECAS_NAO_ENCONTRADAS` e o alerta.
- **Chatbot:**
  - os cenários que usam bronzinas (Sentra, Frontier YD25ETI, March HR16, Kicks) passam a usar peças com preço: válvulas e guias do Livina 2013, camisas, guias, sedes e válvulas do Frontier 2008 Sprint, válvulas do March HR16 e guias do Kicks. Cada teste mantém a sua intenção;
  - "bronzina" passa a ser o caso de M29;
  - um teste novo: a `[INFORMATIVA]` das peças ocultadas no TXT.

### Documentação e regras

- **CLAUDE.md:**
  - na linha da v3: peças sem preço não aparecem na busca por veículo;
  - em "Problemas conhecidos", a nota sobre preço e pares.
- **docs:**
  - `api.md`: a regra nas três rotas e o alerta novo;
  - `dados.md`: os números;
  - `pendencias.md`: P1 e P4 (sem preço e `#NAC_` não aparecem mais nas listagens; continuam abertas para a base) e P22;
  - `chatbot.md`.
- **Skill** (via skill-creator):
  - `api-por-etapa.md`: o alerta novo e a regra;
  - `fluxo-e-mensagens.md`: a busca mostra só peças com preço;
  - `registro-sessao.md`: a `[INFORMATIVA]`.

## Execução

1. Branch `feature/pecas-sem-preco` a partir da `main`.
2. Desenho em `docs/superpowers/specs/2026-12-06-pecas-sem-preco-design.md` e plano TDD em `docs/superpowers/plans/`. Execução nativa e revisão final do branch.
3. Tarefas:
   1. API: regra e alerta, com TDD na base de teste e os testes de listagem atuais ajustados.
   2. Chatbot: `[INFORMATIVA]` das ocultadas.
   3. Migração dos testes de conversa e de `base_real` para peças com preço.
   4. Documentação, CLAUDE.md e skill.
   5. Validação e revisão final.

## Verificação

- `pytest` completo.
- API no ar: `/docs` e `/openapi.json` respondem. `POST /v1/veiculos/pecas [15568]` devolve 7 produtos e o alerta; `GET /v1/pecas/6809` (bronzina sem preço) continua respondendo.
- Auditoria sem falhas e com o SHA-256 da base inalterado.
- Sessão roteirizada por HTTP:
  - "bronzina do Frontier 2008" → M29;
  - "válvula do Livina 2013" → lista com preço;
  - TXT com a `[INFORMATIVA]`.
- Sessão manual com o Gemini real, feita pelo usuário.
