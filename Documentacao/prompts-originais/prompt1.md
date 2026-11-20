## Objetivo 
Quero desenvolver neste projeto uma solução para fornecer orçamentos de peças de motores automotivos de maneira automatizada em um chatbot. A solução deverá receber como entrada principal as peças desejadas para um determinado modelo de veículo. Com essas informações, a aplicação poderá identificar sua motorização e fornecer o orçamento das peças.
 
Os principais atributos dos veículos são: fabricante, modelo, ano de fabricação e combustível.

Fabricante refere-se sempre ao veículo; fornecedor, às peças.

Exemplo de solicitação:
“Preciso de uma bronzina do Frontier 2008.”

## A solução deverá:
- verificar se a mensagem trata de uma consulta sobre disponibilidade ou preço de peças automotivas;
  Caso se trate de outro assunto, o chatbot deverá informar que trabalha exclusivamente com consulta de peças.
- interpretar corretamente a solicitação do comprador para identificar o motor do automóvel e posteriormente as peças;
- questionar informações complementares até que o motor possa ser identificado com precisão;
- buscar na base de dados as peças solicitadas;
- A partir da v3, no caso de peça não encontrada, o sistema irá buscar na base se há sinônimos para o nome de peça fornecido.
  Caso seja encontrado sinônimo(s), refazer a busca usando o(s) sinônimo(s).
- registrar dados ausentes, ambiguidades e itens para revisão humana (em um arquivo TXT)
- **Sub judice**: 

### Outras perguntas aceitáveis:
- A empresa trabalha com peças do fornecedor {X}? (hoje, o único fornecedor é a Riosulense)
- A empresa trabalha com peças para veículos do fabricante {X}?
- A empresa trabalha com peças para o modelo de veículo {Y} ?
- A que tipo de perguntas o chatbot atende (R: consultas exclusivamente sobre peças automotivas de motor).

## Escopo desta primeira versão:
- Elaborar uma API (microserviço) que permita consumir as informações do banco de dados;
- fonte fixa: banco de dados sqlite;
- sem aplicação web nem consulta aos servidores MCP (a consulta à FIPE será avaliada nos requisitos da v2);
- sem chamadas a APIs de LLM dentro do código Python;
- antes de implementar uma tarefa relevante, analisar o objetivo e apresentar um plano;
- não iniciar a implementação até o plano ser aprovado;
- depois da aprovação, executar o plano de forma autônoma;
- seguir test-driven-development durante a implementação;
- O cadastro de sinônimos não faz parte do escopo dessa iteração.

## Escopo da segunda versão:
- Implementar o chatbot, usando o Google Colab e uma LLM, que consumirão nossa API em Python para viabilizar nosso objetivo: consulta de peças.
- Seguir o fluxo de conversa de `Documentacao/requisito/requisito_preliminar_chatbot.txt`.
- Avaliar a consulta à FIPE via MCP.
- O cadastro de sinônimos não faz parte do escopo dessa iteração.

## Escopo da terceira versão:
- Implementar o cadastro de sinônimos, e incorporar à aplicação.
- Implementar interface web para o chatbot (_sugestão: Gradio_)

## O projeto usará:
- Python 3.13;
- FastAPI
- A API de LLM deverá ser compatível com a API da OpenAI.
- A LLM provavelmente será a Gemini.
- Swagger para a documentação da API;
- exclusivamente o ambiente virtual existente em .venv;
- nunca criar outro ambiente virtual;
- Claude Code como agente de desenvolvimento e análise;
- Utilização da skill using-superpowers para desenvolvimento em Python;
- CLAUDE.md para regras permanentes do repositório;
- uma skill específica para a análise dos pedidos de orçamento, criada pelo Claude Code com a skill skill-creator; qualquer tarefa do projeto a utilizará como guia;
- código Python para as etapas determinísticas;
- testes automatizados;
- ao final, gerar requirements.txt com base nas dependências realmente utilizadas;
- Resposta do chatbot como saída.

## Confiabilidade dos dados
- nunca inventar, estimar ou completar valores sem evidência;
- usar null para dados ausentes;
- preservar valor original e valor normalizado;
- sinalizar conflitos, ambiguidades e baixa confiança;
- exigir revisão humana quando necessário.

