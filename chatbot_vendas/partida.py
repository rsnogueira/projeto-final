"""Partida comum ao terminal (__main__) e à página web (web): configuração, API no ar e fábrica de conversas."""

from collections.abc import Callable, Mapping

from chatbot_vendas.api import ClienteApi, Transporte, transporte_urllib
from chatbot_vendas.config import Configuracao, carregar_configuracao
from chatbot_vendas.erros import FalhaTecnica
from chatbot_vendas.fluxo import Conversa
from chatbot_vendas.interpretacao import Interpretador, InterpretadorGemini
from chatbot_vendas.registro import Registro

COMANDO_API = r".venv\Scripts\python.exe -m catalogo_pecas servidor"


def preparar(ambiente: Mapping[str, str], transporte: Transporte | None = None,
             interpretador: Interpretador | None = None) -> tuple[Configuracao, Callable[[], Conversa]]:
    """Confere a chave (ConfiguracaoInvalida) e a API (FalhaTecnica, com o comando para subi-la) e devolve a
    configuração e uma fábrica de conversas: cada chamada cria uma Conversa nova, com o seu próprio TXT. O cliente da
    API e o interpretador não guardam estado da conversa e são compartilhados."""
    config = carregar_configuracao(ambiente)
    api = ClienteApi(transporte or transporte_urllib(config.url_api))
    try:
        api.saude()
    except FalhaTecnica:
        raise FalhaTecnica(f"A API não respondeu em {config.url_api}. Suba-a com: {COMANDO_API}") from None
    interpretacao = interpretador or InterpretadorGemini(config.chave_llm, config.modelo)

    def fabrica() -> Conversa:
        return Conversa(interpretacao, api, Registro(config.pasta_saida))

    return config, fabrica
