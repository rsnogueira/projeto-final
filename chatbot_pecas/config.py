"""Configuração do chatbot, lida das variáveis de ambiente da sessão do terminal."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from chatbot_pecas.erros import ConfiguracaoInvalida

RAIZ_PROJETO = Path(__file__).resolve().parent.parent

VARIAVEL_CHAVE = "GEMINI_API_KEY"
MODELO_PADRAO = "gemini-3.5-flash-lite"
URL_API_PADRAO = "http://127.0.0.1:8000"
SAIDA_PADRAO = "saidas/chat"


@dataclass(frozen=True)
class Configuracao:
    chave_llm: str = field(repr=False)
    modelo: str
    url_api: str
    pasta_saida: Path


def carregar_configuracao(ambiente: Mapping[str, str]) -> Configuracao:
    """Lê GEMINI_API_KEY (obrigatória), CHATBOT_MODELO, ORCAMENTO_API_URL e CHATBOT_SAIDA."""
    chave = (ambiente.get(VARIAVEL_CHAVE) or "").strip()
    if not chave:
        raise ConfiguracaoInvalida(
            f"Defina a variável de ambiente {VARIAVEL_CHAVE} com a chave da API do Gemini "
            f"(PowerShell: $env:{VARIAVEL_CHAVE} = Read-Host \"Chave do Gemini\"; assim a chave não vai para o "
            f"histórico de comandos)."
        )
    saida = Path(ambiente.get("CHATBOT_SAIDA") or SAIDA_PADRAO)
    url_api = (ambiente.get("ORCAMENTO_API_URL") or URL_API_PADRAO).strip().rstrip("/")
    partes = urlsplit(url_api)
    if partes.scheme.lower() not in ("http", "https") or not partes.netloc:
        raise ConfiguracaoInvalida(
            f"ORCAMENTO_API_URL precisa ser um endereço http ou https (ex.: {URL_API_PADRAO}); recebido: {url_api!r}"
        )
    return Configuracao(
        chave_llm=chave,
        modelo=(ambiente.get("CHATBOT_MODELO") or MODELO_PADRAO).strip(),
        url_api=url_api,
        pasta_saida=saida if saida.is_absolute() else RAIZ_PROJETO / saida,
    )
