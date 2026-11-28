"""Interpretação das mensagens pela LLM (a única parte do chatbot com LLM).

A LLM só classifica e extrai; não responde ao usuário. A saída é validada pelo modelo Pydantic `Interpretacao`, e o
fluxo ainda confere cada valor contra o texto do usuário (chatbot_vendas.conferencia) antes de usá-lo.
"""

from typing import Any, Literal, Protocol

from pydantic import BaseModel, ValidationError

from chatbot_vendas.erros import FalhaTecnica


class PerguntaAceitavel(BaseModel):
    tipo: Literal["fornecedor", "fabricante", "fabricante_ou_fornecedor", "modelo", "tipo_de_pergunta"]
    nome: str | None


class PecaPedida(BaseModel):
    nome: str
    quantidade: str | None


class VeiculoPedido(BaseModel):
    modelo: str | None
    ano: str | None
    motorizacao: str | None
    combustivel: str | None
    pecas: list[PecaPedida]


class Interpretacao(BaseModel):
    compreensivel: bool
    intencao: Literal["pedido", "pergunta", "saudacao", "nao_sei", "correcao", "fora_do_tema", "outra"]
    perguntas: list[PerguntaAceitavel]
    veiculos: list[VeiculoPedido]
    pecas_gerais: list[PecaPedida]


class Interpretador(Protocol):
    def interpretar(self, texto: str, contexto: str) -> Interpretacao: ...


PROMPT_SISTEMA = """\
Você interpreta mensagens enviadas a um chatbot de peças de motor automotivo. Você NÃO responde ao usuário:
devolve apenas o JSON do esquema pedido.

Regras:
- Extraia exatamente o que o usuário escreveu. Nunca complete, corrija ou deduza valores: se o usuário escreveu
  "Fronter", devolva "Fronter"; se escreveu "YD25", devolva "YD25".
- Ano: devolva como texto, exatamente como escrito ("08" continua "08"). Sem ano escrito, devolva null.
- Modelo: o nome do veículo como escrito, incluindo a marca se ela vier junto ("Nissan Frontier"). Não separe marca e modelo.
- Motorização: o que o usuário disser do motor (código, cilindrada, válvulas), como escrito.
- Combustível: só se o usuário citar um (flex, gasolina, diesel...), como escrito.
- Peças: cada peça com o nome como escrito e a quantidade, se o usuário disser
  ("2 bronzinas" → nome "bronzinas", quantidade "2"); sem quantidade, null. Peças citadas sem veículo vão em
  pecas_gerais.
- Mais de um veículo na mesma mensagem: um item em veiculos para cada um, com as suas peças.
- compreensivel=false para texto sem sentido. intencao:
  pedido (pede peça ou orçamento), pergunta (fornecedor, fabricante, modelo atendido ou tipo de pergunta atendida),
  saudacao (oi, obrigado), nao_sei (o usuário diz que não sabe o que foi perguntado), correcao (corrige um dado já
  informado, como "na verdade é 2010"), fora_do_tema (assunto que não é peça de motor), outra.
- perguntas: uma por pergunta aceitável; nome = o X como escrito. "Carros", "veículos" ou "modelos da X" é
  fabricante; "fornecedor X" é fornecedor; "trabalham com X?" ou "peças da X?", sem dizer se X é marca de carro ou
  fornecedor de peças, é fabricante_ou_fornecedor; "atendem o modelo Y?" é modelo.
- O contexto informa o estado da conversa e os dados já coletados; use-o só para entender respostas curtas.
"""


TEMPO_LIMITE_MS = 20_000  # por tentativa de chamada ao Gemini
TENTATIVAS = 3  # a biblioteca só repete com retry_options; sem isso, um 503 passageiro já vira M22
CODIGOS_PASSAGEIROS = [408, 429, 500, 502, 503, 504]


class InterpretadorGemini:
    """Interpretador com o SDK oficial google-genai e saída estruturada (response_schema=Interpretacao)."""

    def __init__(self, chave: str, modelo: str, cliente: Any | None = None) -> None:
        if cliente is None:
            from google import genai
            from google.genai import types

            # tempo limite: sem ele, o httpx da biblioteca espera para sempre e a M22 nunca chega;
            # repetição: falhas passageiras do servidor (sobrecarga, cota momentânea) são tentadas de novo
            repeticao = types.HttpRetryOptions(attempts=TENTATIVAS, initial_delay=1.0, max_delay=8.0,
                                               http_status_codes=CODIGOS_PASSAGEIROS)
            cliente = genai.Client(api_key=chave, http_options=types.HttpOptions(timeout=TEMPO_LIMITE_MS,
                                                                                 retry_options=repeticao))
        self._cliente = cliente
        self._modelo = modelo

    def interpretar(self, texto: str, contexto: str) -> Interpretacao:
        from google.genai import types

        config = types.GenerateContentConfig(
            system_instruction=PROMPT_SISTEMA,
            response_mime_type="application/json",
            response_schema=Interpretacao,
            temperature=0,
        )
        try:
            resposta = self._cliente.models.generate_content(
                model=self._modelo, contents=f"{contexto}\n\nMensagem do usuário: {texto}", config=config)
        except Exception as erro:  # o SDK levanta vários tipos; a MENSAGEM pode conter dados da requisição
            codigo, status = getattr(erro, "code", None), getattr(erro, "status", None)  # ex.: 503 UNAVAILABLE
            detalhe = " ".join(str(p) for p in (type(erro).__name__, codigo, status) if p)
            raise FalhaTecnica(f"falha na chamada ao Gemini ({detalhe})") from None
        if isinstance(getattr(resposta, "parsed", None), Interpretacao):
            return resposta.parsed
        try:
            return Interpretacao.model_validate_json(getattr(resposta, "text", None) or "")
        except ValidationError:
            raise FalhaTecnica("o Gemini devolveu uma interpretação inválida") from None
