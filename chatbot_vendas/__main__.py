"""Terminal do chatbot: .venv\\Scripts\\python.exe -m chatbot_vendas (API v1 no ar; GEMINI_API_KEY no .env ou na sessão)."""

import os
import sys
from collections.abc import Callable, Mapping, Sequence

from chatbot_vendas.api import Transporte
from chatbot_vendas.config import ler_ambiente
from chatbot_vendas.entrada import limpar_entrada
from chatbot_vendas.erros import ConfiguracaoInvalida, FalhaTecnica
from chatbot_vendas.interpretacao import Interpretador
from chatbot_vendas.partida import COMANDO_API, preparar  # noqa: F401 (COMANDO_API: compatibilidade)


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
         saida: Callable[[str], None] = print, ambiente: Mapping[str, str] | None = None,
         transporte: Transporte | None = None, interpretador: Interpretador | None = None) -> int:
    """Sem `ambiente`, usa as variáveis da sessão completadas pelo .env da raiz do projeto."""
    _reconfigurar_utf8()
    try:
        _config, fabrica = preparar(ler_ambiente(os.environ) if ambiente is None else ambiente,
                                    transporte, interpretador)
    except (ConfiguracaoInvalida, FalhaTecnica) as erro:
        saida(str(erro))
        return 1
    conversa = fabrica()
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
