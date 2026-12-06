# Interface web do chatbot com Gradio: plano de implementação

> **Para agentes:** sub-skill obrigatória: superpowers:executing-plans (execução nativa). Os passos usam caixas (`- [ ]`).

**Objetivo:** `python -m chatbot_vendas.web` abre, em `127.0.0.1:7860`, uma página no estilo WhatsApp que conversa com a mesma `Conversa` do terminal.

**Desenho:** `docs/superpowers/specs/2026-12-06-interface-web-design.md`.

## Restrições globais

- Só o `.venv`.
- `gradio==6.33.0`, já conferido com `--dry-run`: não troca `fastapi`, `pydantic` nem `uvicorn`.
- O chatbot não importa `sqlite3` nem `catalogo_pecas`.
- Testes sem rede e sem navegador.
- Commits em português, com `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Pontos de atenção da revisão

1. **Mensagem com quebras de linha** (listas M8 e M26): aparece com as linhas preservadas, sem Markdown. Teste na Task 3.
2. **Envio depois de encerrar:** não chama a `Conversa`, que já está fechada. Teste na Task 3.
3. **Duas abas ao mesmo tempo:** TXT com números diferentes. Teste na Task 4.
4. **Falha técnica** (API fora do ar) durante a conversa: M22 na página, e a sessão continua. Teste na Task 3.
5. **Texto vazio ou só com espaços:** não envia. Teste na Task 3.

---

### Task 1: `partida.py` e o terminal sobre ele

- [ ] **Teste:** `preparar(ambiente, transporte, interpretador)` devolve `(config, fabrica)`.
  - Sem chave: levanta `ConfiguracaoInvalida`, com a mensagem de hoje.
  - API fora do ar: levanta `FalhaTecnica`.
  - `fabrica()` cria uma `Conversa` nova a cada chamada.
- [ ] O `__main__` passa a usá-lo. `tests/chatbot/test_main.py` continua verde.
- [ ] Commit "Chatbot: partida comum ao terminal e à web".

### Task 2: M43 no catálogo e na skill

- [ ] **Teste:** catálogo até M43, com `M43 = "Conversa encerrada. Para começar outra, recarregue a página."`.
- [ ] Commit.

### Task 3: `web.py`

**Interfaces:**
- `abrir(fabrica) -> tuple[Conversa, list[dict]]`;
- `enviar(texto, historico, conversa) -> tuple[str, list[dict], Conversa | None]`;
- `encerrar(historico, conversa) -> tuple[list[dict], None]`;
- `encerrar_ao_sair(conversa) -> None`, usado como `delete_callback`;
- `criar_interface(fabrica) -> gr.Blocks`;
- `parametros_de_lancamento(ambiente) -> dict`.

- [ ] **Testes** (`tests/chatbot/test_web.py`):
  - identificação → M3;
  - pedido → M8 com a lista em várias linhas;
  - histórico com `user` e `assistant`;
  - texto vazio;
  - "sair" e o botão: TXT gravado e M43;
  - envio depois de encerrar;
  - M22 com a API em falha;
  - `delete_callback`;
  - componentes da interface (`render_markdown` desligado);
  - lançamento em `127.0.0.1` e `share=False`.
- [ ] `requirements.txt` com `gradio==6.33.0` → commit.

### Task 4: colisão do número do TXT

- [ ] **Teste:** dois `Registro` abertos no mesmo instante recebem `_1` e `_2`; um arquivo já existente nunca é sobrescrito.
- [ ] Commit.

### Task 5: documentação

- [ ] CLAUDE.md, `docs/chatbot.md`, `docs/pendencias.md` (P20) e a skill → commit.

### Task 6: validação e revisão final

- [ ] `pytest` completo, auditoria e SHA.
- [ ] Web no ar com `GET /` 200 e uma conversa pelo `gradio_client`.
- [ ] Revisão final do branch.
