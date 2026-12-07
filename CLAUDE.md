# CLAUDE.md — Vendas de peças de motor: catálogo e chatbot

Regras permanentes deste repositório. O procedimento completo de análise dos pedidos **não** fica aqui: ele fica na skill do projeto (ver "Uso das skills").

## Objetivo do projeto

Chatbot de vendas de peças de motores automotivos, que atende um pedido em linguagem natural, por exemplo: "Preciso de uma bronzina do Frontier 2008."

- Duas partes:
  - **`catalogo_pecas`**: a API de consulta ao catálogo (a base SQLite);
  - **`chatbot_vendas`**: o chatbot, que consulta o catálogo só pela API.
- O chatbot trabalha em fases. Primeiro realiza o pedido (**`realizar_pedido`**); depois, a partir do pedido, prepara o orçamento (**`preparar_orcamento`**):

  ```
  chatbot_vendas
  |_______ realizar_pedido
                |______ preparar_orcamento
  ```

- Atributos principais do veículo: **fabricante, modelo, ano de fabricação e combustível**. Para buscar peças, modelo, ano e peça são obrigatórios; motorização e combustível são opcionais.
- Terminologia: **fabricante** é sempre o do veículo (`FABRICANTE`, via `APLICACAO.CodigoFabricante`); **fornecedor** é sempre o das peças. Hoje todas as peças da base vêm de um único fornecedor, a **Riosulense**. Essa informação foi confirmada pelo usuário: a base não tem coluna de fornecedor.
- Fluxo esperado: dar boas-vindas e identificar o usuário (nome e telefone) → triar a mensagem (é compreensível? trata de peças de motor?) → interpretar o pedido → identificar o motor com precisão, pedindo informações complementares enquanto houver ambiguidade → buscar as peças na base → montar o pedido (peça, quantidade, validação pelo cliente) → gerar JSON com evidências → registrar em TXT dados ausentes, ambiguidades e itens para revisão humana → auditar antes de concluir. A v2 cobre esse fluxo até a identificação do veículo. A v3 (fase `realizar_pedido`) acrescenta a busca de peças e o pedido. O orçamento fica para a fase `preparar_orcamento`.
- Além do pedido, o chatbot responde se a empresa trabalha com peças de um fornecedor, com veículos de um fabricante ou com um modelo de veículo, e que tipo de pergunta atende. Mensagem sobre outro assunto recebe a resposta padrão: o chatbot atende somente consultas de peças de motor.

## Escopo

### v1 — API de consulta `catalogo_pecas` (concluído)
- Microserviço de API em **FastAPI**, servido por **Uvicorn** e documentado via **Swagger** (`/docs`), que expõe as informações do banco.
- Fonte única e fixa: SQLite em `Database/SQLite/db_proj_final.db`.
- Código Python para todas as etapas determinísticas: consulta, normalização, filtragem de motores candidatos, montagem do JSON, verificações de auditoria.
- Testes automatizados.
- `requirements.txt` apenas com as dependências realmente usadas.
- A interpretação da linguagem natural é feita pelo agente, guiado pela skill do projeto.

### v2 — Chatbot: prova de conceito no terminal (requisitos em detalhamento)
- Prova de conceito cuja interface é o terminal, executada localmente pelo `.venv` (ver "Ambiente do projeto"). O chatbot consome a API da v1 por HTTP, com a API no ar.
- Requisito obrigatório: o fluxo de conversa de `Documentacao/requisito/requisito_preliminar_chatbot.txt`, das boas-vindas e da identificação do usuário (nome e telefone) até "veículo encontrado com sucesso". As mensagens do requisito são usadas com a ortografia corrigida.
- A skill do projeto (`.claude/skills/analise-pedido-orcamento/`) é a referência do comportamento: fluxo, mensagens fixas e pendências (ver "Uso das skills").
- Alcance: a v2 usa a API só para identificar o veículo (motorizações e combustíveis). A peça desejada é coletada, por ser dado obrigatório, mas a busca de peças fica para a v3 e o orçamento para a fase `preparar_orcamento`.
- Perguntas aceitáveis:
  - fabricante e modelo: respondidas com os dados da API;
  - tipo de pergunta atendida: texto fixo;
  - fornecedor (Riosulense): configuração fixa do chatbot, apresentada como informação confirmada pelo usuário, e não como evidência da base.
- LLM: Gemini (`gemini-3.5-flash-lite` ou outro que melhor atenda às necessidades do projeto). O modelo é configurável e não fica fixo no código. A chave (token) é lida do arquivo `.env` da raiz do projeto ou de uma variável de ambiente da sessão do terminal, que prevalece sobre o `.env`, e em hipótese alguma é versionada (ver "Regras de engenharia").
- Registro da sessão: um arquivo TXT por sessão, em `saidas/chat/`, com o nome `ddmmaaaa_chat_{#}.txt`. O `{#}` é sequencial no dia e começa em 1 (ex.: `20112026_chat_1.txt`).
  - Cada mensagem começa pela hora do envio e pelo autor: `[HH:MM:SS] Chatbot: …` ou `[HH:MM:SS] Usuário: …`.
  - O fim do arquivo traz a seção de pendências da sessão (dados ausentes, ambiguidades e itens para revisão humana), com o código do alerta e a evidência.
- FIPE: a consulta pelo servidor MCP `fipex` (`.mcp.json`) pode ser usada para dar precisão à identificação e à confirmação do veículo, nos limites de "Confiabilidade dos dados".

### v3 — fase `realizar_pedido`
- Integração com a API para consulta das peças do veículo identificado. O cliente escolhe a peça e a quantidade, pede mais peças (inclusive de outro veículo), valida o pedido com os valores e o total e pode ajustá-lo. O pedido confirmado é gravado em JSON, com evidências. Desenho em `docs/superpowers/specs/2026-11-28-realizar-pedido-design.md`.
- Pedido para os vendedores (decisão do usuário, 2026-12-07): ao lado do JSON, com o mesmo nome e a extensão `.md`, uma versão legível do mesmo pedido, com o nome e o telefone do cliente, os itens, os valores, os totais e a marcação de revisão humana quando exigida. Desenho em `docs/superpowers/specs/2026-12-07-pedido-md-design.md`.
- Peças sem preço (`PrecoProduto` nulo) não aparecem na busca por veículo, porque nunca estiveram no estoque (regra do usuário, 2026-12-06); a API as lista no alerta informativo `PRODUTOS_SEM_PRECO_OCULTOS`. Desenho em `docs/superpowers/specs/2026-12-06-pecas-sem-preco-design.md`.
- Cadastro de sinônimos de peças e nova busca por sinônimo quando a peça não for encontrada, em plano próprio. Onde guardar o cadastro se decide nesse plano: o banco é somente leitura e alterá-lo exige autorização explícita.
- Preço no pedido (decisão do usuário, 2026-12-06; P3 resolvida): o `PrecoProduto` está em reais. Com `QtdEmbalagem` = 1 o produto é vendido por unidade e o preço é unitário; com `QtdEmbalagem` > 1 é vendido em conjunto indivisível de `QtdEmbalagem` peças e o preço é do conjunto (só se diz "unitário" com `QtdEmbalagem` = 1). A quantidade do pedido e a `QtdProduto` contam unidades de venda. O preço aparece na lista de opções, na escolha, na inclusão e na validação, com o total de cada item e do pedido. Opção sem preço confiável não entra no pedido. Desenho em `docs/superpowers/specs/2026-12-06-preco-no-pedido-design.md`.
- Estoque: validado pela `PRODUTO.QtdProduto`, a quantidade disponível (significado confirmado pelo usuário em 2026-12-01). Peça sem estoque é informada ao cliente e não entra no pedido; com estoque menor que o pedido, o chatbot oferece o disponível. A API expõe o valor como `quantidade_disponivel`. Desenho em `docs/superpowers/specs/2026-12-01-estoque-qtdproduto-design.md`.
- Interface web: prova de conceito local com Gradio, além do terminal (`python -m chatbot_vendas.web`, só em `127.0.0.1:7860`, layout no estilo WhatsApp, uma conversa e um TXT por aba). Desenho em `docs/superpowers/specs/2026-12-06-interface-web-design.md`.

### v4 — fase `preparar_orcamento`
- Montagem do orçamento a partir do pedido confirmado (os preços e os totais do pedido já vêm da fase `realizar_pedido`): descontos, frete, condições e o que mais o orçamento exigir.

### Fora do escopo até nova decisão
- Servidores MCP, exceto o `fipex` a partir da v2, e só para identificar e confirmar o veículo.
- Busca por sinônimos antes da v3.
- Busca de peças no chatbot antes da v3.
- Orçamento no chatbot antes da v4, além do preço e dos totais do pedido (descontos, frete, condições).
- Interface web exposta fora deste computador (exige autenticação: P20).
- Qualquer fonte de dados além do SQLite. A FIPE, na v2, só apoia a identificação do veículo. Ela não é fonte de dados de peças, motores nem compatibilidade.

## Ambiente do projeto

- **Python 3.13**, exclusivamente pelo ambiente virtual existente em `.venv` (hoje 3.13.9).
- **Nunca criar outro ambiente virtual** (`python -m venv`, `virtualenv`, `conda`, `uv venv`, ambientes do `poetry` etc.).
- Sempre usar o interpretador do `.venv`: `.venv\Scripts\python.exe`, e pip via `.venv\Scripts\python.exe -m pip`. Nunca usar o Python global.
- Essas regras valem para todo o desenvolvimento e a execução local: API, chatbot da v2 e testes.
- Instalar dependências apenas quando um plano aprovado as exigir.
- Sistema: Windows 11. Terminal principal: PowerShell 5.1 (Git Bash também disponível).
- Stack: FastAPI, Uvicorn, Swagger (gerado pelo FastAPI), pytest para testes. Na v2: LLM Gemini, com a chave no `.env` (não versionado) ou em variável de ambiente da sessão, e, opcionalmente, o servidor MCP `fipex`.
- Base de dados (modelo ER em `Documentacao/MER/modelo_ER_Proj_v1.png`):
  - `APLICACAO`: veículos (`FaixaAno`, `Motorizacao`, `Combustivel`, `DescricaoAplicacao`, `AnoInicioFabricacao`, `AnoFimFabricacao`).
  - `PRODUTO`: peças (inclui `PrecoProduto` e `QtdProduto`, a quantidade disponível).
  - `PRODUTO_APLICACAO`: relação peça × veículo.
  - `FABRICANTE`, `GRUPOPRODUTO`, `TIPOAPLICACAO`: tabelas de apoio.

## Comandos

```powershell
.venv\Scripts\python.exe -m pytest                        # todos os testes
.venv\Scripts\python.exe -m pytest -m "not base_real"     # sem a base real
.venv\Scripts\python.exe -m catalogo_pecas servidor       # API em http://127.0.0.1:8000/docs
.venv\Scripts\python.exe -m catalogo_pecas auditoria      # relatório JSON e Excel em saidas/auditoria/
.venv\Scripts\python.exe -m catalogo_pecas revisao <arquivo.xlsx>   # resumo da revisão manual
.venv\Scripts\python.exe -m chatbot_vendas                # chatbot (API no ar; GEMINI_API_KEY no .env ou na sessão)
.venv\Scripts\python.exe -m chatbot_vendas.web            # chatbot na web: http://127.0.0.1:7860 (API no ar e chave no .env ou na sessão)
.venv\Scripts\python.exe -m pytest -m llm_real            # teste com o Gemini real (exige também $env:CHATBOT_TESTE_LLM_REAL=1 na sessão)
```

Mapa do código: `catalogo_pecas/dados` (conexão e SQL), `dominio` (normalização, alertas, evidências, modelos), `servicos` (regras de negócio), `api` (rotas FastAPI), `auditoria` (invariantes, amostra, relatórios), `cli.py`. Chatbot em `chatbot_vendas/`: `fluxo` (máquina de estados), `realizar_pedido/` (`busca_pecas`, `preco`, `carrinho`, `pedido_md` e `etapas`: a fase de pedido), `interpretacao` (Gemini), `conferencia`, `identificacao`, `compatibilidade`, `selecao` (P17), `api` (cliente HTTP), `mensagens`, `pendencias`, `registro`, `partida` (preparação comum), `__main__` (terminal), `web` (página Gradio); testes em `tests/chatbot/`. Documentação técnica em `docs/` (`api.md`, `dados.md`, `auditoria.md`, `pendencias.md`, `chatbot.md`).

## Processo de trabalho do agente

1. Analisar o objetivo da tarefa.
2. Para toda tarefa relevante (funcionalidade nova, mudança de comportamento, de estrutura, de dependências ou de dados), apresentar um plano e **aguardar aprovação explícita**. Não iniciar a implementação antes disso.
3. Aprovado o plano, executá-lo de forma autônoma até o fim, sem pedir confirmação a cada passo.
4. Interromper e consultar o usuário somente se o plano se mostrar inviável ou incorreto, se surgir uma decisão que cabe ao usuário, ou se for preciso sair do escopo aprovado. Mudança de escopo exige novo plano.
5. Implementar seguindo TDD.
6. Validar e auditar (ver "Validação") antes de declarar a tarefa concluída.
7. Relatar com fidelidade o que foi feito, o que falhou, o que ficou pendente e os itens para revisão humana.

- Restrições explícitas do usuário para uma etapa (ex.: "não crie arquivos", "crie somente X") prevalecem sobre este arquivo e sobre o fluxo de qualquer skill.
- Comunicação com o usuário e documentação em português (pt-BR).

## Uso das skills

- **`superpowers:using-superpowers`**: acionar no início de cada tarefa, para identificar e usar as skills aplicáveis. É a base do desenvolvimento em Python.
- Skills do superpowers por fase:
  - Desenho de funcionalidade nova: `superpowers:brainstorming`
  - Plano: `superpowers:writing-plans`
  - Execução do plano: `superpowers:executing-plans` ou `superpowers:subagent-driven-development`
  - Implementação: `superpowers:test-driven-development`
  - Bugs e falhas de teste: `superpowers:systematic-debugging`
  - Antes de declarar concluído: `superpowers:verification-before-completion`
  - Fim de funcionalidade relevante: `superpowers:requesting-code-review`
- **Skill do projeto para análise dos pedidos de orçamento**:
  - Fica em `.claude/skills/analise-pedido-orcamento/` e foi criada com `skill-creator:skill-creator`.
    - Os cenários de avaliação ficam em `evals/evals.json`.
    - Os resultados das rodadas ficam em `saidas/skill-evals/`, que não é versionada.
    - `tests/test_skill_projeto.py` valida a estrutura e o catálogo de mensagens.
  - É mantida como referência permanente: **toda tarefa do projeto a segue como guia**, inclusive a implementação do chatbot da v2. Ela concentra o procedimento completo de análise, alinhado ao fluxo de conversa do requisito preliminar:
    - triagem da mensagem;
    - perguntas aceitáveis;
    - interpretação do pedido;
    - perguntas complementares;
    - identificação do motor;
    - busca de peças (a partir da v3);
    - evidências e auditoria.
  - Mudanças nela são feitas via `skill-creator:skill-creator`, com plano aprovado.
  - Não improvisar o procedimento de análise. O que a skill não cobrir vira pergunta ao usuário ou mudança na skill.
- Em caso de conflito: pedido direto do usuário > este CLAUDE.md > skills.

## Regras de engenharia

- Python para tudo que é determinístico: a mesma entrada deve produzir a mesma saída.
- Proibido chamar APIs de LLM no pacote da API (`catalogo_pecas`) ou importar nele um SDK de LLM.
- A partir da v2, o chatbot fica num pacote próprio, fora de `catalogo_pecas`. Ele pode chamar a LLM, mas acessa a base somente pela API, nunca o SQLite direto. As dependências do chatbot ficam numa seção própria do `requirements.txt`.
- Na v2, a LLM só interpreta. Ela faz a triagem da mensagem e extrai os dados do pedido (modelo, ano, peça, fabricante, motorização, combustível) em saída estruturada, validada por modelos Pydantic antes do uso. O código conduz o fluxo, faz as perguntas, chama a API e monta as respostas com as mensagens do requisito preliminar.
- Dados pessoais (nome e telefone) são tratados pelo código, sem LLM e sem FIPE, e ficam registrados apenas no TXT da sessão e, por exceção aprovada pelo usuário (2026-12-07), no MD do pedido confirmado, para os vendedores. Nenhum dos dois é versionado. O JSON do pedido continua sem nome e telefone.
- **Banco somente leitura**: abrir o SQLite em modo read-only (`mode=ro`). Nunca alterar `db_proj_final.db`, nem para corrigir dados. Correções viram itens para revisão humana.
- SQL sempre parametrizado. Nunca concatenar entrada do usuário em SQL.
- API: todo endpoint com modelos Pydantic de entrada e de saída, descrição e exemplos, para que o Swagger documente o contrato completo.
- Separar rotas da API, regras de negócio e acesso a dados, para que as regras sejam testáveis sem HTTP.
- Type hints em todo código público.
- Ler e gravar texto em UTF-8, preservando acentos (JSON com `ensure_ascii=False`).
- Testes com pytest, em `tests/`. Não dependem de rede. Usam o banco em modo leitura ou bases SQLite de teste criadas pelos próprios testes em diretório temporário.
- Arquivos de saída (JSON, TXT e outros) são sempre gerados pelo código, nunca editados à mão.
- Nenhuma dependência sem uso real.
- Nenhum segredo ou credencial em código, arquivo versionado, TXT de sessão ou mensagem de erro. A chave da LLM fica só no arquivo `.env` da raiz do projeto, listado no `.gitignore`, ou em variável de ambiente da sessão do terminal.

## Confiabilidade dos dados

- **Nunca inventar, estimar ou completar valores sem evidência na base.**
- Dado ausente = `null`. Nunca usar string vazia, zero ou valor padrão no lugar.
- Preservar sempre, lado a lado, o **valor original** (como está na base) e o **valor normalizado**.
- Todo valor usado no resultado carrega sua evidência: tabela, chave do registro, coluna e valor original.
- Conhecimento do agente e fontes externas (web, MCP) **não são evidência**. No máximo, motivam um item para revisão humana.
- FIPE (a partir da v2):
  - só ajuda a interpretar e confirmar o que o usuário informou (fabricante, modelo, ano);
  - o que o chatbot apresenta sobre o veículo vem da API;
  - divergência entre FIPE e base vira pendência para revisão humana;
  - falha na consulta à FIPE não interrompe o fluxo.
- O chatbot só apresenta valores devolvidos pela API. A única exceção é o fornecedor, informação fixa confirmada pelo usuário. A LLM não completa preço, motor, compatibilidade, fornecedor ou sinônimo com conhecimento próprio.
- Até a v3 não há sinônimos: peça não encontrada é informada ao usuário e registrada para revisão humana, e nem o agente nem a LLM propõem sinônimos. Na v3, o resultado obtido por sinônimo é sinalizado como tal e traz a evidência do registro de sinônimo.
- O motor só é considerado identificado quando a base deixa **exatamente um** candidato. Com mais de um, perguntar informações complementares. Nunca escolher por suposição.
- Com mais de um combustível para o veículo, perguntar qual. Um conflito de combustível da base (o mesmo motor em combustíveis diferentes) continua exigindo revisão humana mesmo depois da resposta do usuário.
- Sinalizar explicitamente conflitos, ambiguidades, duplicidades e baixa confiança.
- Exigir revisão humana quando houver conflito não resolvido, baixa confiança, dado ausente que afete o orçamento, ou preço ausente, zerado ou suspeito.
- Não atribuir significado a colunas desconhecidas sem evidência ou confirmação do usuário. Hoje: `PRODUTO.CpoAuxProd5`, `CpoAuxProd25`, `PCs`, `CodigoSimilar`, `NumeroProdutoPesq`.
- Problemas conhecidos da base, a tratar como conflitos e nunca corrigir em silêncio (medidos em `docs/dados.md`; decisões pendentes em `docs/pendencias.md`):
  - só há veículos Nissan (fabricante 73);
  - não há duplicatas exatas em `APLICACAO`, mas há registros sobrepostos (o mesmo veículo descrito de formas diferentes);
  - há combustíveis conflitantes (ex.: Kicks 2018 aparece como FLEX e como GASOLINA);
  - a maioria dos produtos não tem preço, e os produtos vinculados formam pares "número" × "`#NAC_`número" (os `#NAC_` não têm preço e, desde 2026-12-06, não aparecem na busca por veículo);
  - há 212 vínculos `PRODUTO_APLICACAO` para aplicações inexistentes.

## Validação

Antes de declarar qualquer tarefa concluída:

1. **Testes**: `.venv\Scripts\python.exe -m pytest`, todos passando, com a saída real mostrada.
2. **API**: subir com Uvicorn, confirmar que `/docs` e `/openapi.json` respondem e exercitar os endpoints alterados.
3. **Auditoria**: `.venv\Scripts\python.exe -m catalogo_pecas auditoria` sem falhas de invariante e com o SHA-256 da base inalterado.
4. **Auditoria dos resultados**:
   - todo valor no JSON tem evidência;
   - dados ausentes estão como `null` e registrados;
   - conflitos e ambiguidades estão listados;
   - os itens para revisão humana estão presentes quando exigidos;
   - os totais recalculados batem com os itens (no pedido, desde 2026-12-06, e no orçamento, a partir da v4);
   - a partir da v2, a seção de pendências do TXT da sessão contém todo item para revisão humana das respostas da API usadas na sessão.
5. **Conversa (a partir da v2)**:
   - Validar os cenários do requisito preliminar:
     - boas-vindas e identificação (nome e telefone);
     - mensagem não compreendida;
     - fora de escopo;
     - dado obrigatório ausente;
     - veículo não encontrado;
     - ambiguidade de motor (lista numerada);
     - ambiguidade de combustível;
     - veículo encontrado;
     - perguntas aceitáveis.
   - Conferir o TXT da sessão: nome do arquivo, hora e autor em cada mensagem e seção de pendências.
   - Os testes automatizados usam LLM e FIPE simuladas, sem rede.
   - A execução com o Gemini real é manual, com a chave do usuário. O que não for executado fica registrado como pendente.
6. Falhas são relatadas com a saída do comando, sem omitir nem suavizar.
7. Sem evidência de verificação, não afirmar sucesso.

## Versionamento

- Git, com remoto `origin` (GitHub `rsnogueira/projeto-final`) e branch principal `main`.
- Commit e push **somente quando o usuário pedir**.
- Implementação em branch própria, criada a partir da `main`. A integração acontece após a validação (`superpowers:finishing-a-development-branch`).
- Commits pequenos e coesos, cada um com os testes passando. Mensagens em português, curtas, descrevendo a intenção.
- Nunca versionar `.venv/`, `.claude/settings.local.json`, credenciais ou arquivos temporários.
- `db_proj_final.db` é versionado e não é alterado por código. Qualquer mudança no banco só com autorização explícita.
- `requirements.txt` é versionado e atualizado a cada mudança de dependência.
- Nunca versionar a chave da LLM (nem o `.env`, já listado no `.gitignore`) nem os TXT de sessão do chatbot, que ficam em `saidas/`, já listada no `.gitignore`.
