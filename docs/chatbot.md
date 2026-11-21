# Chatbot v2: prova de conceito no terminal

Conversa do requisito preliminar, das boas-vindas até "Veículo encontrado com sucesso". O comportamento, mensagem por mensagem, é o da skill do projeto (`.claude/skills/analise-pedido-orcamento/`). O desenho está em `docs/superpowers/specs/2026-11-20-chatbot-v2-design.md`.

- O chatbot consulta a API v1 por HTTP. Ele nunca abre o SQLite.
- O Gemini só interpreta as mensagens. As respostas saem do catálogo M1 a M24, montadas pelo código com valores da API.
- A v2 não consulta peças nem preços. Depois de "veículo encontrado", o chatbot avisa que a consulta da peça ainda não está disponível (M11).

## Como rodar

Em dois terminais PowerShell, na raiz do projeto:

```powershell
# terminal 1: a API
.venv\Scripts\python.exe -m orcamento_pecas servidor

# terminal 2: o chatbot
$env:GEMINI_API_KEY = "<sua chave>"
.venv\Scripts\python.exe -m chatbot_pecas
```

A sessão termina com `sair`, Ctrl+Z seguido de Enter (fim da entrada) ou Ctrl+C. Ao terminar, o chatbot mostra onde gravou o TXT.

Na partida, o chatbot confere a chave e chama `GET /v1/saude`. Se faltar a chave ou a API não responder, ele explica o que falta e termina com código 1, sem abrir sessão.

## Variáveis de ambiente

| Variável | Obrigatória | Padrão |
|---|---|---|
| `GEMINI_API_KEY` | sim | — |
| `CHATBOT_MODELO` | não | `gemini-3.5-flash-lite` |
| `ORCAMENTO_API_URL` | não | `http://127.0.0.1:8000` |
| `CHATBOT_SAIDA` | não | `saidas/chat` (relativa à raiz do projeto) |

A chave fica só na variável de ambiente da sessão do terminal. Ela nunca vai para arquivo, TXT ou mensagem de erro.

## TXT da sessão

O TXT da sessão fica em `saidas/chat/ddmmaaaa_chat_{#}.txt`. O `{#}` é sequencial no dia, e um arquivo existente nunca é sobrescrito. `saidas/` está no `.gitignore`, porque o TXT contém nome e telefone.

- Cada mensagem é gravada na hora, no formato `[HH:MM:SS] Chatbot: …` ou `[HH:MM:SS] Usuário: …`.
- No fim fica a seção `=== Pendências da sessão ===`. Ela contém:
  - todo alerta de revisão das respostas da API usadas na sessão (`[REVISÃO]`, uma linha por evidência);
  - ambiguidades e escolhas;
  - dados ausentes;
  - peças não consultadas;
  - informativas;
  - falhas.

## Testes

```powershell
.venv\Scripts\python.exe -m pytest tests/chatbot          # sem rede: LLM simulada e API em processo
```

O teste com o Gemini real fica fora da suíte padrão. Para rodá-lo, com a sua chave:

```powershell
$env:GEMINI_API_KEY = "<sua chave>"; $env:CHATBOT_TESTE_LLM_REAL = "1"
.venv\Scripts\python.exe -m pytest -m llm_real
```

## Mapa do código (`chatbot_pecas/`)

| Módulo | Responsabilidade |
|---|---|
| `fluxo.py` | Máquina de estados `Conversa`: identificação, triagem, perguntas aceitáveis, coleta, busca, listas, tentativas e pendências. |
| `interpretacao.py` | Esquema `Interpretacao` (Pydantic), `PROMPT_SISTEMA` e `InterpretadorGemini` (google-genai). |
| `conferencia.py` | Conferência do que a LLM extraiu contra o texto do usuário; ano; mascaramento de nome e telefone. |
| `identificacao.py` | Nome e telefone, extraídos pelo código, sem LLM. |
| `compatibilidade.py` | Regra de compatibilidade de motor (cilindrada, válvulas, código, cilindros, comando). |
| `selecao.py` | Regra P17 de correspondência de modelo. |
| `api.py` | Cliente da API v1 com transporte injetável (`urllib` ou `TestClient`). |
| `mensagens.py` | Catálogo M1 a M24 (igual ao da skill) e montagem dos textos. |
| `pendencias.py`, `registro.py` | Pendências e TXT da sessão. |
| `config.py`, `erros.py`, `texto.py` | Configuração, erros e normalização. |
| `__main__.py` | Laço do terminal. |
