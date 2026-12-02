# QtdProduto na API e validação da quantidade no chatbot

## Contexto

O usuário acrescentou à base a coluna `PRODUTO.QtdProduto` (commit `0d94857`, script `Database/Utilitarios_Ajuste/atualiza_qtd_produto.py`) e pediu:
1. expor a `QtdProduto` na API;
2. validar, durante a conversa, se a quantidade disponível atende à quantidade pedida.

O usuário definiu o significado: `QtdProduto` é a **quantidade disponível** do produto. Isso dá a fonte que faltava à pendência P21 (estoque).

**Fatos da base**, consultada em modo `ro` em 2026-12-01:
- a coluna é `INTEGER NOT NULL DEFAULT 0`;
- o script sorteou valores (15% zero e 85% entre 1 e 200) só para produtos Nissan com preço;
- das 182 peças ligadas a veículos:
  - 43 têm quantidade > 0: guias (17), válvulas (12), sedes (5), camisas (4), anéis (2), balancim, eixo de comando e mola (1 cada);
  - 8 foram zeradas pelo sorteio;
  - 131 estão em 0 por padrão, porque não têm preço (incluindo todas as `#NAC_`);
- **nenhuma bronzina tem estoque**;
- hoje a API não lê a coluna: `catalogo_pecas/dados/repositorio.py:23,42` e `servicos/pecas.py:73-108`.

## Decisões do usuário (2026-12-01)

1. **Quantidade insuficiente:** o chatbot oferece o disponível ("Temos 27 de … Deseja essa quantidade?"). Com "sim", o item entra com o disponível; com "não", a peça não entra. Com 0, só informa, e a peça não entra (regra P21).
2. **Lista de opções (M26/M34):** as linhas com quantidade 0 ganham "— sem estoque". O número exato não é mostrado na lista.
3. **Zero:** `0` significa sem estoque. Os 131 zeros por padrão viram a pendência P22, para revisão humana. Os valores atuais são fictícios, gerados pelo script.

## Parte 1: expor `QtdProduto` na API (`catalogo_pecas`)

- **`dados/repositorio.py`:** `QtdProduto` entra no `ESQUEMA` de `PRODUTO` (a auditoria só lê colunas permitidas) e no `_SELECT_PECAS`. O `obter_produto` já usa `p.*`.
- **`dominio/modelos.py`:** campo novo em `Produto`, `quantidade_disponivel: ValorRastreado[int]`. A descrição diz: "Quantidade disponível (PRODUTO.QtdProduto; significado confirmado pelo usuário em 2026-12-01)". Assim, todas as rotas de peças passam a devolvê-lo, com evidência:
  - `/v1/veiculos/pecas`;
  - `/v1/veiculos/{codigo}/pecas`;
  - `/v1/pecas`;
  - `/v1/pecas/{codigo}`.
- **`servicos/pecas.py` (`montar_produto`):** `valor_de(linha, "PRODUTO", chave, "QtdProduto", _inteiro(...))`, no mesmo padrão de `QtdEmbalagem`. Um valor que não seja inteiro vira `null`, com `DADO_AUSENTE`.
- **Auditoria:**
  - a conferência dos valores rastreados (`auditoria/verificacoes.py`, `valores_rastreados`) passa a cobrir o campo novo;
  - um invariante novo, `QtdProduto ≥ 0`, em todos os produtos.
- **`tests/dados/base_teste.sql`:** a coluna entra na base de teste, com valores próprios.
- **Exemplos do Swagger** atualizados.

## Parte 2: validar a quantidade na conversa (`chatbot_vendas`)

**Disponível de uma opção** (`realizar_pedido/busca_pecas.py`):
- `Opcao.disponivel() -> int` devolve o **maior** `quantidade_disponivel.normalizado` entre os códigos do par. `Opcao.codigo_estoque()` devolve o código que tem esse valor.
- Escolha minha: não somar os dois códigos, para não contar duas vezes se forem o mesmo item (P4), e nunca dividir um item entre dois códigos. Hoje todos os `#NAC_` estão em 0, então o disponível é o do código sem `#NAC_`.
- Valor ausente conta como 0 e gera `[REVISÃO]`.

**Lista** (`etapas._texto_opcoes`): a linha de uma opção com disponível 0 vira `{descrição} ({número}) — sem estoque`.

**Inclusão** (`etapas._escolher_opcao` e `_incluir`). O disponível efetivo é o disponível menos o que já está no carrinho daquela opção, porque a mesma peça pode ser pedida duas vezes. Com a quantidade pedida Q e o efetivo D:

| Situação | Resposta |
|---|---|
| D = 0, na escolha (direta ou pela lista) | **M41**; a peça não entra e segue a fila, sem perguntar a quantidade |
| Q ≤ D | M39, como hoje |
| 0 < D < Q | **M40**, e o estado vira `ACEITA_DISPONIVEL` |

No estado `ACEITA_DISPONIVEL`:
- "sim" inclui D (M39);
- "não" ou outra negativa responde a M37;
- resposta inválida repete a M40, e na 3ª a peça sai (M37);
- pedido novo ou pergunta aceitável seguem a regra dos outros estados do pedido.

**Ajuste** ("item N: Q"): se Q passar do disponível descontados os outros itens da mesma opção, responde **M42** e mostra a M30 de novo. Nada muda no pedido.

**Confirmação:** não confere de novo. A base é somente leitura, e as quantidades da sessão vêm da mesma resposta da API, guardada em cache.

**JSON do item:** ganha `estoque: {codigo_produto, quantidade_disponivel}`, com a evidência de `PRODUTO.QtdProduto`. Os produtos inteiros já trazem o campo.

**TXT** (`[INFORMATIVA]`):
- `{peça}: sem estoque ({número}); não entrou no pedido`;
- `{peça}: pedida {Q}, disponível {D}; o cliente aceitou` ou `recusou`.

**Mensagens novas** (textos propostos; entram na skill e nos dois testes do catálogo):

| Id | Texto |
|---|---|
| M40 | `Temos {disponível} de {peça escolhida} em estoque. Deseja essa quantidade?` |
| M41 | `Não temos {peça escolhida} em estoque. A peça não entrou no pedido.` |
| M42 | `Não temos estoque para {quantidade} de {peça escolhida}. O item {n} continua com {quantidade anterior}.` |

E o sufixo de linha ` — sem estoque` nas listas M26/M34.

**Estado da conversa:**
- `ACEITA_DISPONIVEL` entra em `ESTADOS_DO_PEDIDO`;
- o atributo novo `_oferta` (a quantidade oferecida) entra em `_ESTADO_DA_CONVERSA`, para a transação por rodada.

## Documentação e regras

- **CLAUDE.md:**
  - a linha de estoque da v3 passa a "validada pela `QtdProduto` (quantidade disponível, significado confirmado pelo usuário em 2026-12-01)";
  - o mapa do código.
- **docs:**
  - `api.md`: o campo novo;
  - `dados.md`: a coluna e a sua distribuição;
  - `pendencias.md`: P21 resolvida; P22 nova, com os 131 zeros por padrão e os valores fictícios do script;
  - `chatbot.md`.
- **Skill** (via skill-creator):
  - M40 a M42 e o sufixo "sem estoque";
  - a regra de estoque na seção "Fase realizar_pedido";
  - `api-por-etapa.md`: o campo novo;
  - `registro-sessao.md`: pendências e JSON.

## Execução

1. Branch `feature/estoque-qtdproduto` a partir da `main`, que já tem a fase `realizar_pedido` (PR #1).
2. Salvar o desenho em `docs/superpowers/specs/2026-12-01-estoque-qtdproduto-design.md` e o plano TDD em `docs/superpowers/plans/`. Executar em modo nativo, com revisão final do branch.
3. Tarefas, cada uma com teste antes do código:
   1. Catálogo M40 a M42 (skill e testes do catálogo).
   2. API: repositório, modelo, serviço, base de teste, Swagger e invariante da auditoria.
   3. `Opcao.disponivel` e o sufixo "sem estoque" na lista.
   4. Validação na inclusão, `ACEITA_DISPONIVEL`, ajustes, JSON e TXT.
   5. Migrar os testes de conversa atuais.
      - Hoje eles usam peças sem estoque (todas as bronzinas estão em 0): os do caminho principal passam a usar peças com estoque, como as camisas e guias do Frontier 2008 Sprint e as válvulas e guias do Livina 2013.
      - As bronzinas ficam nos cenários "sem estoque".
   6. Documentação, CLAUDE.md e skill.
   7. Validação completa e revisão final.

## Verificação

- **API:**
  - `quantidade_disponivel` com a evidência `PRODUTO {CodigoProduto} QtdProduto`, nas quatro rotas de peças;
  - na base real: 1337 → 189 e 1338 → 0;
  - valor não inteiro na base de teste → `null` e `DADO_AUSENTE`;
  - a auditoria confere o campo novo e o invariante ≥ 0.
- **Conversa** (base real, LLM simulada):
  - opção com estoque e Q ≤ D: M39;
  - Q > D: M40, depois "sim" (M39 com D) ou "não" (M37);
  - opção marcada "— sem estoque" e escolhida: M41;
  - escolha direta de uma peça sem estoque: M41;
  - mesma peça duas vezes: a M40 oferece o restante;
  - ajuste acima do disponível: M42 e M30;
  - três inválidas na M40: M37;
  - JSON com `estoque` e a sua evidência;
  - TXT com as `[INFORMATIVA]` de estoque.
- **Validação do CLAUDE.md:**
  - `pytest` completo;
  - API no ar, com `/docs`, `/openapi.json` e `POST /v1/veiculos/pecas` mostrando `quantidade_disponivel`;
  - auditoria sem falhas e com o SHA-256 da base inalterado;
  - uma sessão roteirizada por HTTP;
  - sessão manual com o Gemini real, feita pelo usuário.
