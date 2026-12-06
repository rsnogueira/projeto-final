# Chatbot de vendas: prova de conceito no terminal

Conversa do requisito preliminar, das boas-vindas até "Veículo encontrado com sucesso" (v2), e a fase `realizar_pedido` (v3): as peças do veículo, a escolha, a quantidade e a validação do pedido. O comportamento, mensagem por mensagem, é o da skill do projeto (`.claude/skills/analise-pedido-orcamento/`). Os desenhos estão em:
- `docs/superpowers/specs/2026-11-20-chatbot-v2-design.md`;
- `docs/superpowers/specs/2026-11-28-realizar-pedido-design.md`.

- O chatbot consulta a API v1 por HTTP. Ele nunca abre o SQLite.
- O Gemini só interpreta as mensagens. As respostas saem do catálogo M1 a M42, montadas pelo código com valores da API.
- O pedido não mostra preço: o orçamento é da fase seguinte, `preparar_orcamento`. O estoque é conferido pela `QtdProduto` (quantidade disponível), exposta pela API como `quantidade_disponivel`.

## Como rodar

Em dois terminais PowerShell, na raiz do projeto:

```powershell
# terminal 1: a API
.venv\Scripts\python.exe -m catalogo_pecas servidor

# terminal 2: o chatbot
$env:GEMINI_API_KEY = Read-Host "Chave do Gemini"
.venv\Scripts\python.exe -m chatbot_vendas
```

Use o `Read-Host` para informar a chave. Se a chave for escrita direto no comando (`$env:GEMINI_API_KEY = "..."`), o PowerShell grava essa linha em texto puro no histórico de comandos. Se isso já aconteceu, revogue a chave no painel do Google e gere outra.

A sessão termina com `sair`, Ctrl+Z seguido de Enter (fim da entrada) ou Ctrl+C. Ao terminar, o chatbot mostra onde gravou o TXT.

Na partida, o chatbot confere a chave e chama `GET /v1/saude`. Se faltar a chave ou a API não responder, ele explica o que falta e termina com código 1, sem abrir sessão.

## Falhas do Gemini

- **Falhas passageiras são repetidas:** os códigos 408, 429, 500, 502, 503 e 504 (sobrecarga, cota momentânea) têm até 3 tentativas, com espera crescente de 1 a 8 s, e cada tentativa tem tempo limite de 20 s.
- **Se todas falharem:** o chatbot responde a M22 e mantém a conversa. O TXT registra `[FALHA]` com o tipo, o código e o status, por exemplo `falha na chamada ao Gemini (ServerError 503 UNAVAILABLE)`, sem a chave e sem a mensagem original do servidor.
- **Respostas negativas às listas** de motor e de combustível ("não", "nenhum desses", "não sei") são reconhecidas pelo código e recebem a M20 sem chamar o Gemini.

## Pedido (fase realizar_pedido)

Depois da M10, o chatbot busca as peças do veículo com `POST /v1/veiculos/pecas`, uma chamada por veículo. Usa as aplicações do motor escolhido e, quando o combustível do motor é conflitante na base, todas as aplicações do motor.

- **Seleção, sem LLM** (`realizar_pedido/busca_pecas.py`):
  - só entram peças do tipo pedido, isto é, o grupo da peça corresponde à primeira palavra do pedido;
  - delas, ficam as que têm mais palavras do pedido na descrição;
  - se tudo casou, a lista é a M26, ou a escolha é direta quando há uma linha só;
  - senão, a lista é a M34 ("opções mais próximas");
  - nada do tipo: M29.

  Os pares "número" × "`#NAC_`número" aparecem como uma linha.
- **Estados** (`realizar_pedido/etapas.py`):
  1. escolha da peça (M26/M34);
  2. quantidade (M27; inválida, M33);
  3. inclusão (M39);
  4. mais peças (M28);
  5. validação sem preço (M30);
  6. ajuste (M32: "tirar o 2", "item 1: 4");
  7. confirmação (M31).

  Número, quantidade, "sim"/"não" e os comandos de ajuste são entendidos pelo código.
- **Outro veículo** volta à identificação e mantém o pedido. Uma peça nova sem veículo ("e o pistão?") usa o mesmo veículo.
- **Peças sem preço:** a API não as mostra na busca por veículo (nunca estiveram no estoque); o alerta `PRODUTOS_SEM_PRECO_OCULTOS` vira `[INFORMATIVA]` no TXT, com os códigos. Hoje nenhuma bronzina tem preço, então "bronzina" recebe a M29.
- **Estoque** (`PRODUTO.QtdProduto`, exposta pela API como `quantidade_disponivel`):
  - na lista, a opção sem estoque aparece com "— sem estoque"; escolhida, responde a M41, e a peça não entra;
  - quantidade acima do disponível: a M40 oferece o disponível ("sim" inclui; "não" tira a peça);
  - o disponível desconta o que já está no pedido da mesma opção; num par `#NAC_`, vale o maior dos dois códigos, sem somar;
  - ajuste acima do disponível: M42, e o item não muda.
- **Pedido confirmado:** `saidas/chat/ddmmaaaa_chat_{#}_pedido_{k}.json`, em UTF-8, sem nome nem telefone. Contém, para cada item:
  - o veículo, com as aplicações da API (com evidência), os alertas do veículo e a origem de cada campo;
  - os produtos da API, inteiros e com evidência;
  - a quantidade;
  - os alertas (`PRECO_AUSENTE`, `POSSIVEL_PRODUTO_DUPLICADO`).

## Variáveis de ambiente

| Variável | Obrigatória | Padrão |
|---|---|---|
| `GEMINI_API_KEY` | sim | — |
| `CHATBOT_MODELO` | não | `gemini-3.5-flash-lite` |
| `CATALOGO_API_URL` | não | `http://127.0.0.1:8000` |
| `CHATBOT_SAIDA` | não | `saidas/chat` (relativa à raiz do projeto) |

A chave fica só na variável de ambiente da sessão do terminal. Ela nunca vai para arquivo, TXT ou mensagem de erro.

## TXT da sessão

O TXT da sessão fica em `saidas/chat/ddmmaaaa_chat_{#}.txt`. O `{#}` é sequencial no dia, e um arquivo existente nunca é sobrescrito. A codificação é UTF-8 com BOM, para que o PowerShell 5.1 (`Get-Content`), o Bloco de Notas e o Excel mostrem os acentos corretamente. `saidas/` está no `.gitignore`, porque o TXT contém nome e telefone.

- Cada mensagem é gravada na hora, no formato `[HH:MM:SS] Chatbot: …` ou `[HH:MM:SS] Usuário: …`.
- No fim fica a seção `=== Pendências da sessão ===`. Ela contém:
  - todo alerta de revisão das respostas da API usadas na sessão (`[REVISÃO]`, uma linha por evidência);
  - ambiguidades e escolhas;
  - dados ausentes;
  - peças não encontradas para o veículo;
  - informativas, por exemplo:
    - opções aproximadas;
    - combustível conflitante;
    - pedido confirmado (com o nome do JSON);
    - pedido não confirmado ao encerrar (com os itens);
  - falhas.

## Testes

```powershell
.venv\Scripts\python.exe -m pytest tests/chatbot          # sem rede: LLM simulada e API em processo
```

O teste com o Gemini real fica fora da suíte padrão. Para rodá-lo, com a sua chave:

```powershell
$env:GEMINI_API_KEY = Read-Host "Chave do Gemini"; $env:CHATBOT_TESTE_LLM_REAL = "1"
.venv\Scripts\python.exe -m pytest -m llm_real
```

## Segurança

**Injeção de prompt**
- A LLM não tem ferramentas: não chama a API nem acessa nada.
- Ela só devolve um JSON, validado pelo modelo Pydantic `Interpretacao`.
- Toda resposta ao usuário sai do catálogo M1 a M42, montada pelo código com valores da API.
- Valor extraído que não aparece no texto do usuário é descartado (`conferencia.py`).
- Um valor extraído só entra numa resposta como **trecho literal do texto do usuário** (até 60 caracteres), nunca como a string devolvida pela LLM. Assim, símbolos, homóglifos ou caracteres de controle gerados pela LLM não chegam ao usuário. Tudo o que o chatbot envia passa ainda por uma limpeza final (`limpar_saida`).
- Uma tentativa de injeção só consegue confundir a interpretação: a pessoa recebe, no máximo, o próprio texto de volta, e nenhum dado inventado chega à resposta.

**Banco de dados**
- O chatbot não importa `sqlite3` nem `catalogo_pecas`; `tests/test_isolamento_llm.py` garante isso.
- Ele usa 4 rotas GET e uma POST (`/v1/veiculos/pecas`), todas de leitura.
- A API abre o banco em modo somente leitura (`mode=ro` e `PRAGMA query_only`).
- O SQL é sempre parametrizado, e o texto digitado nunca chega ao SQL: a correspondência de modelo é feita em Python.
- A API escuta só em `127.0.0.1`.
- `CATALOGO_API_URL` só aceita `http` ou `https`.

**Entrada do usuário** (`entrada.py`, `fluxo.py`)
- Caracteres de controle e invisíveis são removidos antes de gravar e de processar.
- Mensagem com mais de 500 caracteres recebe a M25, sem chamar a LLM.

**Dados pessoais**
- Nome e telefone são tratados pelo código, sem LLM.
- Antes de qualquer chamada à LLM, o texto troca:
  - o nome cadastrado, completo ou só o primeiro nome, por `[NOME]` (o sobrenome sozinho não é mascarado, porque pode ser nome de peça, como "Correia");
  - telefones no formato brasileiro (com ou sem DDD e +55) por `[TELEFONE]`;
  - CPF por `[CPF]`;
  - CNPJ por `[CNPJ]`;
  - e-mail por `[EMAIL]`.
- O TXT guarda o texto sem máscara e fica em `saidas/`, fora do git.

**Chave**
- A chave fica só na variável de ambiente e não aparece no `repr` da configuração.
- Erros do SDK são relatados sem a mensagem original.
- Os testes conferem que a chave não vai para o TXT nem para a saída do terminal.

**Responsabilidade do operador** (pendências em `docs/pendencias.md`)
- Por quanto tempo guardar os TXT com dados pessoais (P18).
- Os termos de uso de dados do plano do Gemini (P19).
- Autenticação antes de expor a API fora de `127.0.0.1` (P20).

## Mapa do código (`chatbot_vendas/`)

| Módulo | Responsabilidade |
|---|---|
| `fluxo.py` | Máquina de estados `Conversa`: identificação, triagem, perguntas aceitáveis, coleta, busca, listas, tentativas e pendências. |
| `realizar_pedido/busca_pecas.py` | Seleção das peças do veículo (tipo, detalhe, exato) e pares `#NAC_`. |
| `realizar_pedido/carrinho.py` | Itens do pedido, quantidade, comandos de ajuste, linhas da M30 e JSON do pedido. |
| `realizar_pedido/etapas.py` | Estados do pedido (mixin `EtapasPedido` da `Conversa`). |
| `interpretacao.py` | Esquema `Interpretacao` (Pydantic), `PROMPT_SISTEMA` e `InterpretadorGemini` (google-genai). |
| `conferencia.py` | Conferência do que a LLM extraiu contra o texto do usuário; ano; mascaramento de dados pessoais antes da LLM. |
| `entrada.py` | Limpeza da entrada: sem caracteres de controle nem invisíveis de formatação. |
| `identificacao.py` | Nome e telefone, extraídos pelo código, sem LLM. |
| `compatibilidade.py` | Regra de compatibilidade de motor (cilindrada, válvulas, código, cilindros, comando). |
| `selecao.py` | Regra P17 de correspondência de modelo. |
| `api.py` | Cliente da API v1 (GET e o POST de peças) com transporte injetável (`urllib` ou `TestClient`). |
| `mensagens.py` | Catálogo M1 a M42 (igual ao da skill) e montagem dos textos. |
| `pendencias.py`, `registro.py` | Pendências e TXT da sessão. |
| `config.py`, `erros.py`, `texto.py` | Configuração, erros e normalização. |
| `__main__.py` | Laço do terminal. |
