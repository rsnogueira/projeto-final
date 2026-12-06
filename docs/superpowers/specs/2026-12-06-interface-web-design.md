# Interface web do chatbot com Gradio

## Contexto

Requisito do usuário (2026-12-06): o chatbot também roda numa interface web com Gradio, com layout semelhante ao do WhatsApp: o histórico da conversa em cima e, embaixo, uma caixa de texto com o botão "Enviar". O CLAUDE.md punha a interface web "fora do escopo até nova decisão"; este pedido é essa decisão.

**Estado atual:**
- **Terminal:** `chatbot_vendas/__main__.py` monta a `Conversa`. Ele:
  - lê a configuração;
  - confere a API (`/v1/saude`);
  - cria o `InterpretadorGemini` e o `Registro`;
  - chama `iniciar()`, depois `responder()` a cada mensagem e, no fim, `encerrar()`, que grava o TXT.
- **A `Conversa` não depende do terminal:** recebe um texto e devolve as mensagens. A web só precisa de outra "casca".
- **Gradio:** não está instalado. A última versão é a 6.33.0.

## Decisões do usuário (2026-12-06)

1. **Acesso só neste computador:** a página escuta em `127.0.0.1` (porta 7860), sem link público e sem senha. A API continua em `127.0.0.1:8000`.
2. **Encerramento:** um botão discreto "Encerrar conversa" no topo, mais o encerramento automático quando a aba é fechada ou fica inativa. Digitar "sair" também encerra.
3. **O terminal continua funcionando.** A web é uma segunda interface da mesma `Conversa`.

## Desenho

### Dependência

- **`gradio`** fixado na versão mais recente compatível com as já fixadas (`fastapi==0.162.4`, `pydantic==2.14.3`, `uvicorn==0.54.0`), conferida antes com `pip install --dry-run`.
  - **Se o Gradio exigir trocar essas versões, paro e consulto o usuário.**
- Entra na seção "chatbot" do `requirements.txt`, que `tests/test_requirements.py` confere.

### Código (`chatbot_vendas`)

- **`partida.py` (novo):** sai do `__main__.py` o que as duas interfaces usam:
  - `preparar(ambiente, transporte, interpretador)`: confere a chave e a API e devolve a configuração e uma fábrica de `Conversa`. Falha com a mesma mensagem de hoje.
  - O terminal passa a usá-lo, sem mudança de comportamento.
- **`web.py` (novo):** `python -m chatbot_vendas.web`.
  - **Funções testáveis sem navegador:**
    - `abrir(fabrica) -> (Conversa, histórico)`: M1 e M2;
    - `enviar(texto, histórico, conversa) -> ("", histórico, conversa)`: a mensagem do usuário e as do chatbot entram no histórico (`role` `user` e `assistant`); "sair" encerra;
    - `encerrar(histórico, conversa)`: chama `conversa.encerrar()` (grava o TXT), mostra a M43 e desativa a caixa e o botão.
  - **`criar_interface(fabrica) -> gr.Blocks`:**
    - **Uma `Conversa` por aba do navegador** (`gr.State`), criada no `load`. O `delete_callback` do `State`, com `time_to_live` de 30 minutos, encerra a conversa quando a aba fecha ou fica inativa, e o TXT é gravado.
    - **Layout no estilo WhatsApp:**
      - barra verde no topo, com "Assistente de peças de motor" e o botão "Encerrar conversa";
      - `gr.Chatbot(type="messages")` com fundo bege, balões do cliente em verde-claro à direita e do chatbot em branco à esquerda;
      - embaixo, a caixa "Digite uma mensagem" e o botão "Enviar" (Enter também envia);
      - mensagens de várias linhas (listas) com a quebra preservada.
  - **Lançamento:** `server_name="127.0.0.1"`, `share=False`, porta configurável (`CHATBOT_WEB_PORTA`, padrão 7860).
- **`registro.py`:** quando duas abas abrem ao mesmo tempo, o mesmo número de TXT pode colidir (abertura em modo `"x"`). O registro passa a tentar o número seguinte, e nunca sobrescreve.
- **`mensagens.py` e a skill:** M43, `Conversa encerrada. Para começar outra, recarregue a página.`
  - A web não mostra o caminho do TXT ao cliente; esse caminho só aparece no terminal do operador.

### Segurança e privacidade (escolhas minhas)

- **Sem HTML nem Markdown nas mensagens** (`render_markdown=False` e sanitização): o texto do usuário e as descrições das peças aparecem literalmente, e nada injeta links ou HTML na página.
- **Telemetria do Gradio desligada** (`analytics_enabled=False` e `GRADIO_ANALYTICS_ENABLED=False`): nenhuma informação de uso vai para fora.
- **Fontes do sistema:** sem carregar fontes da internet.
- **O resto continua como hoje:**
  - nome e telefone só no TXT;
  - a chave só na variável de ambiente;
  - limite de 500 caracteres;
  - mascaramento antes da LLM.
- **Expor a página fora deste computador** continua dependendo de autenticação (P20).

## Testes (sem rede e sem navegador)

- **`tests/chatbot/test_web.py`**, com a LLM simulada e a API em processo:
  - `abrir` traz M1 e M2;
  - `enviar` monta o histórico com `user` e `assistant`, numa conversa completa até a M3;
  - texto vazio não envia;
  - "sair" e o botão encerram, gravam o TXT e mostram a M43;
  - o `delete_callback` grava o TXT;
  - a interface tem o `Chatbot` sem Markdown, a caixa, o botão "Enviar" e o "Encerrar conversa";
  - o lançamento usa `127.0.0.1` e `share=False`.
- **`test_registro.py`:** a colisão de número usa o próximo livre.
- **`test_main.py`:** continua passando, porque o terminal usa o `partida.py`.
- **`test_isolamento_llm.py`:** a web não importa `sqlite3` nem `catalogo_pecas`.
- **`test_requirements.py`:** `gradio` instalado na versão fixada.

## Documentação

- **CLAUDE.md:**
  - a interface web sai de "Fora do escopo" e entra no escopo da v3 ("prova de conceito local com Gradio");
  - o comando `python -m chatbot_vendas.web`;
  - o mapa do código.
- **`docs/chatbot.md`:**
  - como rodar a web;
  - o layout;
  - o encerramento;
  - a segurança.
- **`docs/pendencias.md`:** a P20 cita a página web.
- **Skill** (via skill-creator): M43 e uma nota de que o comportamento vale para o terminal e para a web.

## Execução

1. Branch `feature/interface-web` a partir da `main`.
2. Desenho em `docs/superpowers/specs/2026-12-06-interface-web-design.md` e plano TDD em `docs/superpowers/plans/`. Execução nativa e revisão final do branch.
3. Tarefas:
   1. Dependência: `--dry-run`, instalação e `requirements.txt`.
   2. `partida.py` e o terminal sobre ele.
   3. M43 no catálogo e na skill.
   4. `web.py`: funções, interface e lançamento.
   5. Colisão do número do TXT.
   6. Documentação e CLAUDE.md.
   7. Validação e revisão final.

## Verificação

- `pytest` completo.
- **Ponta a ponta**, sem navegador:
  1. API e web no ar;
  2. `GET http://127.0.0.1:7860` responde 200;
  3. o `gradio_client` (vem com o Gradio) conduz uma conversa pelas mesmas funções da página, com o Gemini simulado: boas-vindas, identificação, pedido e "sair";
  4. o TXT é conferido.
- **API e auditoria:** a API não muda, mas a validação do CLAUDE.md roda inteira (auditoria e SHA).
- **Pendente para o usuário:**
  - conferir o visual no navegador;
  - fazer uma sessão com o Gemini real pela web.
