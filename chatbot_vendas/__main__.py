"""Terminal do chatbot: .venv\\Scripts\\python.exe -m chatbot_vendas (com a API v1 no ar e GEMINI_API_KEY definida)."""

import os
import sys
from collections.abc import Callable, Mapping, Sequence

from chatbot_vendas.api import ClienteApi, Transporte, transporte_urllib
from chatbot_vendas.config import carregar_configuracao
from chatbot_vendas.entrada import limpar_entrada
from chatbot_vendas.erros import ConfiguracaoInvalida, FalhaTecnica
from chatbot_vendas.fluxo import Conversa
from chatbot_vendas.interpretacao import Interpretador, InterpretadorGemini
from chatbot_vendas.registro import Registro

COMANDO_API = r".venv\Scripts\python.exe -m catalogo_pecas servidor"


def _reconfigurar_utf8() -> None:
    """Console do Windows com saída redirecionada usa cp1252 e quebra nos acentos: força UTF-8 quando dá."""
    for fluxo in (sys.stdout, sys.stdin):
        reconfigurar = getattr(fluxo, "reconfigure", None)
        if reconfigurar is not None:
            try:
                reconfigurar(encoding="utf-8")
            except (ValueError, OSError, TypeError):
                pass


def main(argv: Sequence[str] | None = None, *, entrada: Callable[[str], str] = input,
         saida: Callable[[str], None] = print, ambiente: Mapping[str, str] = os.environ,
         transporte: Transporte | None = None, interpretador: Interpretador | None = None) -> int:
    _reconfigurar_utf8()
    try:
        config = carregar_configuracao(ambiente)
    except ConfiguracaoInvalida as erro:
        saida(str(erro))
        return 1
    api = ClienteApi(transporte or transporte_urllib(config.url_api))
    try:
        api.saude()
    except FalhaTecnica:
        saida(f"A API não respondeu em {config.url_api}. Suba-a com: {COMANDO_API}")
        return 1
    conversa = Conversa(interpretador or InterpretadorGemini(config.chave_llm, config.modelo), api,
                        Registro(config.pasta_saida))
    try:
        for mensagem in conversa.iniciar():
            saida(f"Chatbot: {mensagem}")
        while True:
            try:
                texto = entrada("Você: ")  # BOM e caracteres de controle saem em Conversa.responder
            except EOFError:
                break
            if limpar_entrada(texto).lower() == "sair":
                break
            for mensagem in conversa.responder(texto):
                saida(f"Chatbot: {mensagem}")
    except KeyboardInterrupt:
        pass
    finally:
        caminho = conversa.encerrar()
        saida(f"Sessão gravada em {caminho}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
