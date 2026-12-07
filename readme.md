# Projeto Final - Chatbot para orçamento de peças de motor automotivo

#### Alunos: [Gustavo Santos](https://github.com/gugahh) e [Rafael Nogueira](https://github.com/rsnogueira)
#### Orientadora: [Evelyn Batista](https://github.com/evysb)


---

Trabalho apresentado ao curso [Inteligência Artificial Generativa & Large Language Models](https://ica.ele.puc-rio.br/cursos/ia-generativa-large-language-models/) como pré-requisito para conclusão de curso e obtenção de crédito na disciplina "PROJ 2025.2".

- [Link para o código](https://github.com/rsnogueira/projeto-final).


---

### Resumo

O negócio que pretendemos implementar se trata de um *chatbot* para venda (ou melhor, da *pré-venda*) de peças para motor para revendedoras - peças estas tanto para motores automotivos, como para outros tipos de máquinas (ex: geradores elétricos à gasolina). Note que trata-se de um negócio do tipo *B2B*, ou seja: nosso cliente final não são pessoas físicas, mas sim lojas de varejo de autopeças. Donde as peças serem vendidas ou de forma unitária (ex: pistão para o VW Gol) ou em pacotes com múltiplas unidades. 
De modo a facilitar, considere que forneceremos principalmente peças para motores automotivos.   

O sistema não tem o objetivo de realizar as vendas propriamente ditas (o que envolveria controle de estoque, entregas, devoluções, etc), mas sim de apenas gerar um *pré-pedido* - quais peças o nosso cliente deseja para qual modelo de veículo/motorização, em qual quantidade, e qual o custo de tais peças. Uma vez que o cliente confirme o pedido, este é registrado tanto no formato  *json* - para fácil integração com outros sistemas - como em *markdown* - de modo a facilitar a consulta por parte dos vendedores da empresa. Posteriormente os vendedores consultam estes registros, e entram em contato com os clientes, finalizando então a venda.  

#### EXEMPLO:
- O nosso cliente deseja camisas de cilindro para a sua **NISSAN FRONTIER**, diesel, ano 2004. O motor do veículo dele é o **4.07 TCA SPRINT 2.8 12V L4 SOHC**. O sistema verifica se a peça existe no catálogo, tem preço atribuído, e tem quantidade em estoque (via API/Base de dados), antes de responder.   
*(Nota: diferentes modelos de veículo, de diferentes fabricantes, podem utilizar o mesmo motor, e portanto, utilizarem as mesmas peças; por exemplo, o Jeep Renegade utiliza motores da Stellantis, que podem ser encontrados também no Fiat Toro).*

   
O sistema foi programado em Python, utilizando o modelo (LLM) **Gemini** (*gemini-3.5-flash-lite*). Foram criadas duas interfaces para o sistema: o *chatbot* pode ser consultado em modo texto, ou **Gradio** (web). O chatbot realiza todas as consultas por meio de uma API que criamos, utilizando chamadas diretas (via HTTP - API REST), garantindo assim a eficiência das buscas ao modelo de dados. Não utilizamos MCP neste projeto.

#### Modelo de IA: 
- A escolha foi feita pela Gemini (gemini-3.5-flash-lite) foi feito porque este modelo fala português coloquial muito bem, conseguindo separar com facilidade e alto índice de acerto os pedaços de informação que precisamos para realizar a busca via API. Por exemplo:
>  Quero uma **Bronzina** (*peça*) para o meu **Fox** (*modelo*) **1.0** (*motorização*) **2003** (*ano*) **FLEX**  (*Combustível*).

Não precisamos de um raciocínio sofisticado, pois todos os dados já estão na base; precisamos também de uma geração JSON consistente e de qualidade para a saída e chamadas à API; além disso, precisamos de baixa latência, alta disponibilidade, e baixo custo por mensagem. E este modelo *lite* nos pareceu atender a todos estes requisitos.

Outros concorrentes que poderiam ter sido utilizados seriam o *Claude Haiku*, que é muito inteligente para um modelo lite, mas tem custo por mensagem superior a outros modelos similares; Ou ainda, o GPT mini ou nano, que possuem ótimo custo, além de grande base instalada de clientes (o que, de certa forma, atesta sua confiabilidade).

#### Persistência: 
O sistema utiliza uma base relacional no formato **SQLite**, normalizada, que foi escolhido por ser fácil de ser embutida diretamente no projeto (além de ótima velocidade para usuário único). Tivemos que realizar alguns acertos de dados, então reforçamos que o usuário se ater, nos testes, a buscar por peças do fabricante **NISSAN**, que estão bastante corretas. Modelos de outros fabricantes quase certamente irão incorrer em **erro** de "veículo não encontrado".   

> A base de dados pode ser encontrada aqui:   
**./Database/SQLite/db_proj_final.db**

As nossas tabelas possuem a seguinte estrutura:
![Modelo de dados](./Documentacao/MER/modelo_ER_Proj_v1.png)

### Inicializando o sistema

> **Pré-requisitos:** **Python 3.13** instalado e uma **chave da API do Gemini**.
> Os comandos devem ser executados na **raiz do projeto**, a pasta onde está o `requirements.txt`. Cada passo traz duas versões: **Windows (PowerShell)** e **Linux (bash)**.

#### 1. Criar o ambiente virtual

Após baixar o código do projeto no git, crie o ambiente virtual uma única vez, com o nome `.venv`, porque todos os comandos do projeto usam esse caminho:

**Windows (PowerShell):**
```powershell
py -3.13 -m venv .venv
.venv\Scripts\python.exe --version    # deve mostrar Python 3.13.x
```

**Linux (bash):**
```bash
python3.13 -m venv .venv
.venv/bin/python --version            # deve mostrar Python 3.13.x
```

> 💡 Não é preciso "ativar" o ambiente: basta chamar sempre o Python do `.venv` (`.venv\Scripts\python.exe` no Windows, `.venv/bin/python` no Linux). Assim você nunca usa o Python global por engano.
>
> No Debian/Ubuntu, se o comando `venv` falhar, instale antes o pacote do sistema: `sudo apt install python3.13-venv`.

#### 2. Instalar as dependências

**Windows (PowerShell):**
```powershell
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**Linux (bash):**
```bash
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
```

**Opcional:** para confirmar que está tudo certo, rode os testes automatizados. Eles rodam localmente (não utilizam rede).

**Windows (PowerShell):**
```powershell
.venv\Scripts\python.exe -m pytest
```

**Linux (bash):**
```bash
.venv/bin/python -m pytest
```

#### 3. Configurar a chave do Gemini

O chatbot precisa da variável `GEMINI_API_KEY`, que pode vir de dois lugares:

| Opção | Windows (PowerShell) | Linux (bash) |
|---|---|---|
| **Arquivo `.env`** na raiz (recomendado) | Crie o arquivo `.env` com a linha `GEMINI_API_KEY=sua_chave_aqui` | Igual: crie o arquivo `.env` com a linha `GEMINI_API_KEY=sua_chave_aqui` |
| **Variável da sessão** (vale só para o terminal aberto) | `$env:GEMINI_API_KEY = Read-Host "Chave do Gemini"` | `read -rsp "Chave do Gemini: " GEMINI_API_KEY && export GEMINI_API_KEY` |

Na variável da sessão, os comandos acima pedem a chave no terminal, para que ela não fique no histórico de comandos. Se as duas existirem, a variável da sessão prevalece.   
**OBS**: O arquivo `.env` já está no `.gitignore`: **nunca versione a chave**.

Variáveis opcionais, que também podem ir no `.env`:
- `CHATBOT_MODELO`: padrão `gemini-3.5-flash-lite`;
- `CATALOGO_API_URL`: padrão `http://127.0.0.1:8000`;
- `CHATBOT_SAIDA`: padrão `saidas/chat`.

#### 4. Inicializando a API (catálogo de peças)  

**Windows (PowerShell):**
```powershell
.venv\Scripts\python.exe -m catalogo_pecas servidor
```

**Linux (bash):**
```bash
.venv/bin/python -m catalogo_pecas servidor
```

- A documentação (via *Swagger*) fica em **http://127.0.0.1:8000/docs**.
- **OBS: Deixe este terminal aberto.**  
   O chatbot consulta o catálogo por meio desta API, então ela precisa estar no ar.

#### 5. Inicializando o chatbot, no modo linha de comando

Abra um **segundo terminal**, também na raiz do projeto:

**Windows (PowerShell):**
```powershell
.venv\Scripts\python.exe -m chatbot_vendas
```

**Linux (bash):**
```bash
.venv/bin/python -m chatbot_vendas
```

O chatbot dá as boas-vindas, pede o nome e o telefone do cliente, e depois pergunta qual o pedido.   
Exemplo: *"Preciso de uma bronzina do Frontier 2008"*.

#### 6. Inicializando o chatbot via interface web (Gradio)

Com a API ainda no ar, rode em outro terminal:

**Windows (PowerShell):**
```powershell
.venv\Scripts\python.exe -m chatbot_vendas.web
```

**Linux (bash):**
```bash
.venv/bin/python -m chatbot_vendas.web
```

Abra **http://127.0.0.1:7860** no navegador. A interface imita o WhatsApp e cada aba é uma conversa separada.

> 🔒 A página só é acessível localmente (no seu computador). Não há link público.

#### Resumo rápido das configurações

**Windows (PowerShell):**
```powershell
# uma única vez
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
# criar o .env com GEMINI_API_KEY=...

# terminal 1: API
.venv\Scripts\python.exe -m catalogo_pecas servidor

# terminal 2: chatbot (escolha um)
.venv\Scripts\python.exe -m chatbot_vendas        # terminal
.venv\Scripts\python.exe -m chatbot_vendas.web    # web (Gradio)
```

**Linux (bash):**
```bash
# uma única vez
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
# criar o .env com GEMINI_API_KEY=...

# terminal 1: API
.venv/bin/python -m catalogo_pecas servidor

# terminal 2: chatbot (escolha um)
.venv/bin/python -m chatbot_vendas        # terminal
.venv/bin/python -m chatbot_vendas.web    # web (Gradio)
```

### Exemplos de Uso do sistema - casos de sucesso
Aqui está uma lista de pesquisas que devem retornar peças (*o produto tem preço, e a quantidade em estoque é maior que zero*):

- Veículo: Nissan **Frontier** 2003-2005, diesel, motor 4.07 TCA SPRINT 2.8 12V L4 SOHC:
  - CAMISAS DE CILINDRO MWM SPRINT C/ PARACHAMA STD
  - GUIA DE VALVULA MWM SPRINT 4.07/6.07 +0,05
  - SEDE DE VALVULA ADM SPRINT +0,20

- Veículo: Nissan **GRAND LIVINA** 2013-2015, FLEX, motor MR18DE 1.8 16V L4 DOHC:
   - GUIA DE VALVULA ADM TIIDA 1.8 16V STD
   - GUIA DE VALVULA ESC TIIDA 1.8 16V +0,20
   - VALVULA ADM NISSAN TIDA 18 16V

- Veículo: Nissan **MARCH 1.0**, FLEX, motor D4D HI-POWER 1.0 16V L4 SOHC
   - GUIA DE VALVULA CLIO 1.0 16V FLEX +0,05
   - GUIA DE VALVULA CLIO 1.0 16V FLEX +0,20
   - VALVULA ADM CLIO/TWINGO D4F 10/12 L 16V
   - VALVULA ESC CLIO/TWINGO D4F 10/12 L 16V

Caso deseje uma lista completa de peças em estoque para o fabricante Nissan, abra a base SQLite em:   *./Database/SQLite/db_proj_final.db* e execute a query:

```
    -- Verificação (1): Carros + produtos que tem quant em estoque.
    Select 
        ap.DescricaoAplicacao , ap.Motorizacao , ap.Combustivel , ap.FaixaAno ,    
        p.CodigoProduto, p.DescricaoProduto, p.PrecoProduto,  
        p.QtdProduto
    from PRODUTO p
    inner join PRODUTO_APLICACAO pa on pa.CodigoProduto = p.CodigoProduto 
    inner join APLICACAO ap on ap.CodigoAplicacao = pa.CodigoAplicacao 
    WHERE ap.CodigoFabricante = 73	-- NISSAN
    and p.PrecoProduto is not null 
    AND QtdProduto > 0
    Order by 1 asc, 2 asc, 4 asc, 6 asc;
```

#### Onde ficam os resultados
Ao finalizar com sucesso um pré-pedido, os arquivos serão gravados em  `saidas/chat/` (pasta que não é versionada):

| Arquivo | Conteúdo |
|---|---|
| `ddmmaaaa_chat_N.txt` | Registro da conversa, com a hora e o autor de cada mensagem e as pendências da sessão |
| `ddmmaaaa_chat_N_pedido_M.json` | Pedido confirmado, com evidências, para integração com outros sistemas |
| `ddmmaaaa_chat_N_pedido_M.md` | O mesmo pedido em versão legível, para os vendedores |

Por exemplo, caso o cliente Gustavo Santos, tel 21 99669-6969, solicite, para uma NISSAN FRONTIER, ano 2003, duas peças específicas, a saída para os vendedores (*markdown*) será como esta aqui:
```
## Pedido feito em 07/12/2026, às 11:42:29

### Cliente
 Nome: Gustavo Santos   
 Telefone: 21 996696969  

### Itens do Pedido
1. Veículo: **NISSAN FRONTIER, 2003**   
   motor: 4.07 TCA SPRINT 2.8 12V L4 SOHC, DIESEL   
   Item: ==CAMISAS DE CILINDRO MWM SPRINT C/ PARACHAMA STD== (61.151.080)   
   Quantidade: 1 conjunto de 2 peças   
   Valor do conjunto: R$ 104,66   
   Total: R$ 104,66   
2. Veículo: **NISSAN FRONTIER, 2003**   
   motor: 4.07 TCA SPRINT 2.8 12V L4 SOHC, DIESEL   
   Item: ==GUIA DE VALVULA MWM SPRINT 4.07/6.07 STD== (11.785.080)   
   Quantidade: 4 conjuntos de 24 peças   
   Valor do conjunto: R$ 9,12   
   Total: R$ 36,48   

### Total do pedido: R$ 141,14
```

### Validação 
Conforme já foi dito, para cada solicitação de peça a LLM espera um formato mais ou menos padrão, que inclui as informações necessárias, por exemplo:

>  Quero uma **Bronzina** (*peça*) para o meu **Fox** (*modelo*) **1.0** (*motorização*) **2003** (*ano*) **FLEX**  (*Combustível*).

O sistema, ao perceber a ausência de dados importantes, realiza perguntas adicionais, tentando chegar ao dado que realmente precisa (que é a motorização), para só então ser capaz de realizar a busca por peças. Note que apenas os dados **modelo**, **ano** e **peça desejada** são realmente obrigatórios. Motorização e combustível só são solcitados quando na base existe mais de uma opção de motorização possível.

Caso seja fornecido uma entrada notadamente ilegal (sem sentido ou ilógica), como:
> Quero um sanduíche para o meu Poodle

O sistema exibe uma mensagem de erro:
>Desculpe. Sou um assistente especializado em informações sobre peças de motor automotivo.

O sistema se recusa a responder a quaisquer solicitações que não sejam referentes à busca de peças.

Caso seja pedido um veículo válido, mas não existente na base de dados (por exemplo):
>Quero um virabrequim  para o meu Fusca 1978

O sistema responde:
>Não encontramos este veículo na base FUSCA, 1978; certifique-se de que os dados estão corretos.

Caso seja pedida uma peça inexistente para um veículo válido, por exemplo:
>Quero um sanduíche para o meu Nissan March 1.0 2011 FLEX

O sistema não tem como verificar a peça antes de tentar obter a motorização. Ao selecionar um motor, dentre as opções oferecidas, só então o sistema vai verificar a existência da peça, e, ao não encontrá-la, vai informar o erro; exemplo:
>Não encontramos sanduíche para NISSAN MARCH, 2011, motor D4D HI-POWER 1.0 16V L4 SOHC, FLEX.

### Limitações e Próximos Passos.
- O sistema não "lembra" o último veículo selecionado, caso se deseje adicionar ao pedido mais peças para o mesmo veículo. Isso deveria ser melhorado numa versão posterior.
- Dicionário de Sinônimos: Muitas peças que estão na base possuem nomes alternativos. Exemplo: a peça "sonda lambda" também é conhecida por: "sensor de oxigênio" ou "Sensor HEGO", entre outros. Uma tabela, ou mesmo um RAG contendo estes sinônimos, poderia ser implementado numa versão futura.

---

Matrículas: 
* Gustavo Henrique Nunes dos Santos - 252.100.077
* Rafael de Souza Nogueira - 252.100.197

Pontifícia Universidade Católica do Rio de Janeiro

Curso de Pós Graduação [Inteligência Artificial Generativa & Large Language Models](https://ica.ele.puc-rio.br/cursos/ia-generativa-large-language-models/)
