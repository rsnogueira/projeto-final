# Chatbot de vendas: prova de conceito no terminal

Conversa do requisito preliminar, das boas-vindas até "Veículo encontrado com sucesso" (v2), e a fase `realizar_pedido` (v3): as peças do veículo, a escolha, a quantidade e a validação do pedido. O comportamento, mensagem por mensagem, é o da skill do projeto (`.claude/skills/analise-pedido-orcamento/`). Os desenhos estão em:
- `docs/superpowers/specs/2026-11-20-chatbot-v2-design.md`;
- `docs/superpowers/specs/2026-11-28-realizar-pedido-design.md`.

- O chatbot consulta a API v1 por HTTP. Ele nunca abre o SQLite.
- O Gemini só interpreta as mensagens. As respostas saem do catálogo M1 a M45, montadas pelo código com valores da API.
- O pedido mostra o preço em reais: unitário quando `QtdEmbalagem` = 1, do conjunto quando é maior. Também mostra o total de cada item e o do pedido (ver "Preço"). O estoque é conferido pela `QtdProduto` (quantidade disponível), exposta pela API como `quantidade_disponivel`. Descontos, frete e o restante do orçamento são da fase seguinte, `preparar_orcamento`.

## Como rodar

Em dois terminais PowerShell, na raiz do projeto:

```powershell
# terminal 1: a API
.venv\Scripts\python.exe -m catalogo_pecas servidor

# terminal 2: o chatbot (a chave vem do .env ou da sessão; veja abaixo)
.venv\Scripts\python.exe -m chatbot_vendas
```

### Chave do Gemini: arquivo `.env` ou variável de ambiente

A chave pode ser informada de duas formas:

1. **Arquivo `.env`** na raiz do projeto, com a linha:
   ```
   GEMINI_API_KEY=sua-chave
   ```
   O chatbot lê o arquivo na partida, no terminal e na web, sem precisar de nenhum comando. O `.env` está no `.gitignore` e nunca é versionado.
2. **Variável de ambiente** da sessão do terminal:
   ```powershell
   $env:GEMINI_API_KEY = Read-Host "Chave do Gemini"
   ```
   Use o `Read-Host`. Se a chave for escrita direto no comando (`$env:GEMINI_API_KEY = "..."`), o PowerShell grava essa linha em texto puro no histórico de comandos. Se isso já aconteceu, revogue a chave no painel do Google e gere outra.

Se a chave estiver nos dois lugares, vale a variável de ambiente. Assim dá para testar outra chave sem editar o arquivo. Uma variável em branco não esconde o `.env`. Sem o arquivo, o chatbot usa só a variável de ambiente, como antes.

A sessão termina com `sair`, Ctrl+Z seguido de Enter (fim da entrada) ou Ctrl+C. Ao terminar, o chatbot mostra onde gravou o TXT.

Na partida, o chatbot confere a chave (do `.env` ou da sessão) e chama `GET /v1/saude`. Se faltar a chave ou a API não responder, ele explica o que falta e termina com código 1, sem abrir sessão.

## Interface web (Gradio)

Além do terminal, o chatbot roda numa página web no estilo WhatsApp: o histórico em cima e, embaixo, a caixa "Digite uma mensagem" com o botão "Enviar" (Enter também envia).

```powershell
# terminal 1: a API
.venv\Scripts\python.exe -m catalogo_pecas servidor

# terminal 2: a página (a chave vem do .env ou da sessão)
.venv\Scripts\python.exe -m chatbot_vendas.web      # abra http://127.0.0.1:7860
```

- **Uma conversa por aba**, com o seu próprio TXT em `saidas/chat/`. Duas abas ao mesmo tempo nunca gravam no mesmo arquivo.
- **Encerramento** (grava o TXT e mostra a M43):
  - botão "Encerrar conversa", no topo;
  - digitar "sair";
  - fechar ou recarregar a aba (na hora);
  - deixar a aba inativa por 30 minutos;
  - parar o servidor (Ctrl+C): as conversas ainda abertas gravam o TXT com as pendências.

  Depois disso, a caixa e os botões ficam desativados; para outra conversa, recarregue a página.
- **Segurança e privacidade:**
  - a página escuta só em `127.0.0.1`, sem link público (`share=False`) e sem senha (P20);
  - as mensagens aparecem como texto literal: o HTML é escapado e o Markdown fica desligado;
  - a telemetria do Gradio está desligada, e a página usa as fontes do sistema;
  - a página não mostra o caminho do TXT ao cliente.
- **Porta:** 7860, ou a da variável `CHATBOT_WEB_PORTA`.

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
  2. quantidade (M27 por unidade, M45 por conjunto; inválida, M33);
  3. inclusão (M39);
  4. mais peças (M28);
  5. validação com os valores e o total do pedido (M30);
  6. ajuste (M32: "tirar o 2", "item 1: 4");
  7. confirmação (M31).

  Número, quantidade, "sim"/"não" e os comandos de ajuste são entendidos pelo código.
- **Outro veículo** volta à identificação e mantém o pedido. Uma peça nova sem veículo ("e o pistão?") usa o mesmo veículo.
- **Peças sem preço:** a API não as mostra na busca por veículo (nunca estiveram no estoque); o alerta `PRODUTOS_SEM_PRECO_OCULTOS` vira `[INFORMATIVA]` no TXT, com os códigos. Hoje nenhuma bronzina tem preço, então "bronzina" recebe a M29.
- **Preço** (regra do usuário de 2026-12-06; desenho em `docs/superpowers/specs/2026-12-06-preco-no-pedido-design.md`):
  - o `PrecoProduto` está em reais. Com `QtdEmbalagem` = 1, o produto é vendido por unidade e o preço é unitário; com `QtdEmbalagem` > 1, é vendido em conjunto indivisível de `QtdEmbalagem` peças e o preço é do conjunto;
  - a quantidade pedida e o estoque contam unidades de venda: "2" de um conjunto de 4 são 2 conjuntos (8 peças);
  - na lista: `GUIA … (11.785.080) — R$ 9,12 o conjunto de 24 peças` ou `EIXO … — R$ 449,61 a unidade`;
  - na escolha: M27 (`Preço unitário: R$ 449,61.`) ou M45 (`Cada conjunto tem 24 peças e custa R$ 9,12.`);
  - na inclusão (M39) e em cada linha da M30: a quantidade, o valor e o total do item; a M30 termina com `Total do pedido: R$ …`;
  - os totais são calculados em `Decimal` (preço × quantidade; soma dos itens), e os centavos são só da exibição;
  - opção sem preço confiável (preço não numérico, zerado ou negativo, par com preços ou embalagens diferentes, `QtdEmbalagem` ausente ou menor que 1): ` — preço indisponível` na lista; escolhida, M44, e a peça não entra (`[REVISÃO]` com os valores da base).
- **Estoque** (`PRODUTO.QtdProduto`, exposta pela API como `quantidade_disponivel`; conta conjuntos quando `QtdEmbalagem` > 1):
  - na lista, a opção sem estoque aparece com "— sem estoque"; escolhida, responde a M41, e a peça não entra;
  - quantidade acima do disponível: a M40 oferece o disponível ("sim" inclui; "não" tira a peça);
  - o disponível desconta o que já está no pedido da mesma opção; num par `#NAC_`, vale o maior dos dois códigos, sem somar;
  - ajuste acima do disponível: M42, e o item não muda.
- **Pedido confirmado:** `saidas/chat/ddmmaaaa_chat_{#}_pedido_{k}.json`, em UTF-8, sem nome nem telefone. Contém, para cada item:
  - o veículo, com as aplicações da API (com evidência), os alertas do veículo e a origem de cada campo;
  - os produtos da API, inteiros e com evidência;
  - a quantidade, em unidades de venda;
  - o `preco`: a moeda (`BRL`), a unidade de venda (`unidade` ou `conjunto`), as peças por unidade de venda, o valor, o total do item, o código e as evidências de `PrecoProduto` e `QtdEmbalagem`;
  - os alertas (`PRECO_AUSENTE`, `POSSIVEL_PRODUTO_DUPLICADO`).

  O pedido traz também a `moeda` e o `total_pedido`. Os valores ficam em texto decimal exato, para que os totais possam ser recalculados.
- **Pedido para os vendedores:** ao lado do JSON, com o mesmo nome e a extensão `.md` (`…_pedido_{k}.md`), uma versão legível do mesmo pedido, montada a partir do mesmo dicionário do JSON (`realizar_pedido/pedido_md.py`). Por exceção aprovada pelo usuário (2026-12-07), o MD traz o **nome e o telefone** do cliente; o JSON continua sem eles. Contém:
  - o título com a data e a hora da confirmação (`## Pedido feito em 06/12/2026, às 20:14:20`);
  - o cliente: nome e telefone (DDD, espaço e número; `(não informado)` se faltar);
  - os itens numerados: `Veículo: **NISSAN FRONTIER, 2004**`, `motor: {motorização}, {combustível}` (a parte ausente é omitida), `Item: =={descrição}== ({número})`, a quantidade (`3` ou `2 conjuntos de 2 peças`), `Valor unitário` ou `Valor do conjunto`, o `Total` do item e, quando o item exige revisão humana, `Revisão: {mensagem} ({código}); …` com os alertas `revisao` do veículo e da peça;
  - `### Total do pedido: R$ …`.

  Os dois arquivos são gravados juntos, em UTF-8 e sem sobrescrever: se um deles já existir, nenhum é gravado, a rodada volta atrás (M22) e a falha vai para as pendências. Desenho em `docs/superpowers/specs/2026-12-07-pedido-md-design.md`.

## Variáveis de ambiente e arquivo `.env`

| Variável | Obrigatória | Padrão | Aceita no `.env` |
|---|---|---|---|
| `GEMINI_API_KEY` | sim | — | sim |
| `CHATBOT_MODELO` | não | `gemini-3.5-flash-lite` | sim |
| `CATALOGO_API_URL` | não | `http://127.0.0.1:8000` | sim |
| `CHATBOT_SAIDA` | não | `saidas/chat` (relativa à raiz do projeto) | sim |
| `CHATBOT_WEB_PORTA` | não | `7860` (só na página web) | não |

- O `.env` fica na raiz do projeto (`chatbot_vendas/config.py`, `ARQUIVO_ENV`), e não na pasta de onde o comando é chamado.
- A variável de ambiente da sessão prevalece sobre o `.env`, a menos que esteja em branco. Outras linhas do `.env` são ignoradas, e o arquivo não altera as variáveis da sessão.
- Os valores são lidos literalmente: `${...}` não é expandido. Aspas, comentários (`#`) e o prefixo `export` são aceitos.
- A chave fica só no `.env`, que não é versionado, ou na variável de ambiente da sessão. Ela nunca vai para arquivo versionado, TXT ou mensagem de erro.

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

O teste com o Gemini real fica fora da suíte padrão. Ele usa a chave do `.env` ou da sessão, mas só roda quando `CHATBOT_TESTE_LLM_REAL=1` está definida na sessão. Essa trava nunca é lida do `.env`, para que a suíte padrão não chame o Gemini por acidente.

```powershell
$env:CHATBOT_TESTE_LLM_REAL = "1"     # e, sem .env: $env:GEMINI_API_KEY = Read-Host "Chave do Gemini"
.venv\Scripts\python.exe -m pytest -m llm_real
```

## Segurança

**Injeção de prompt**
- A LLM não tem ferramentas: não chama a API nem acessa nada.
- Ela só devolve um JSON, validado pelo modelo Pydantic `Interpretacao`.
- Toda resposta ao usuário sai do catálogo M1 a M45, montada pelo código com valores da API.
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
- Por quanto tempo guardar os TXT de sessão e os MD de pedido, que têm dados pessoais (P18).
- Os termos de uso de dados do plano do Gemini (P19).
- Autenticação antes de expor a API fora de `127.0.0.1` (P20).

## Mapa do código (`chatbot_vendas/`)

| Módulo | Responsabilidade |
|---|---|
| `fluxo.py` | Máquina de estados `Conversa`: identificação, triagem, perguntas aceitáveis, coleta, busca, listas, tentativas e pendências. |
| `realizar_pedido/busca_pecas.py` | Seleção das peças do veículo (tipo, detalhe, exato) e pares `#NAC_`. |
| `realizar_pedido/carrinho.py` | Itens do pedido, quantidade, comandos de ajuste, linhas da M30 (com valores e total) e JSON do pedido. |
| `realizar_pedido/pedido_md.py` | Pedido confirmado em Markdown para os vendedores (com nome e telefone), a partir do dicionário do JSON. |
| `realizar_pedido/preco.py` | Preço da opção (unidade ou conjunto, pela `QtdEmbalagem`), texto em reais e quantidades em conjuntos. |
| `realizar_pedido/etapas.py` | Estados do pedido (mixin `EtapasPedido` da `Conversa`). |
| `interpretacao.py` | Esquema `Interpretacao` (Pydantic), `PROMPT_SISTEMA` e `InterpretadorGemini` (google-genai). |
| `conferencia.py` | Conferência do que a LLM extraiu contra o texto do usuário; ano; mascaramento de dados pessoais antes da LLM. |
| `entrada.py` | Limpeza da entrada: sem caracteres de controle nem invisíveis de formatação. |
| `identificacao.py` | Nome e telefone, extraídos pelo código, sem LLM. |
| `compatibilidade.py` | Regra de compatibilidade de motor (cilindrada, válvulas, código, cilindros, comando). |
| `selecao.py` | Regra P17 de correspondência de modelo. |
| `api.py` | Cliente da API v1 (GET e o POST de peças) com transporte injetável (`urllib` ou `TestClient`). |
| `mensagens.py` | Catálogo M1 a M45 (igual ao da skill) e montagem dos textos. |
| `pendencias.py`, `registro.py` | Pendências e TXT da sessão. |
| `config.py`, `erros.py`, `texto.py` | Configuração, erros e normalização. |
| `partida.py` | Preparação comum ao terminal e à web: chave, API no ar e fábrica de conversas. |
| `__main__.py` | Laço do terminal. |
| `web.py` | Página web (Gradio) no estilo WhatsApp: uma conversa por aba. |
