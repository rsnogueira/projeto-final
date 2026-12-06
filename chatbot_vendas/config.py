"""Configuração do chatbot: variáveis de ambiente da sessão e, se existir, o arquivo .env da raiz do projeto."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

from chatbot_vendas.erros import ConfiguracaoInvalida

RAIZ_PROJETO = Path(__file__).resolve().parent.parent
ARQUIVO_ENV = RAIZ_PROJETO / ".env"  # nunca versionado (.gitignore)

VARIAVEL_CHAVE = "GEMINI_API_KEY"
VARIAVEIS_CHATBOT = (VARIAVEL_CHAVE, "CHATBOT_MODELO", "CATALOGO_API_URL", "CHATBOT_SAIDA")
MODELO_PADRAO = "gemini-3.5-flash-lite"
URL_API_PADRAO = "http://127.0.0.1:8000"
SAIDA_PADRAO = "saidas/chat"


@dataclass(frozen=True)
class Configuracao:
    chave_llm: str = field(repr=False)
    modelo: str
    url_api: str
    pasta_saida: Path


def ler_ambiente(ambiente: Mapping[str, str], arquivo_env: Path | None = None) -> dict[str, str]:
    """Junta as variáveis do chatbot definidas no .env às da sessão, sem alterar a sessão.

    A variável da sessão prevalece sobre o .env, a menos que esteja em branco. Do .env só entram as
    VARIAVEIS_CHATBOT. Sem o arquivo, o resultado é o próprio ambiente da sessão.
    """
    arquivo = ARQUIVO_ENV if arquivo_env is None else arquivo_env
    resultado = dict(ambiente)
    if not arquivo.is_file():
        return resultado
    for nome, valor in dotenv_values(arquivo, encoding="utf-8", interpolate=False).items():
        if nome in VARIAVEIS_CHATBOT and valor is not None and not (resultado.get(nome) or "").strip():
            resultado[nome] = valor
    return resultado


def carregar_configuracao(ambiente: Mapping[str, str]) -> Configuracao:
    """Lê GEMINI_API_KEY (obrigatória), CHATBOT_MODELO, CATALOGO_API_URL e CHATBOT_SAIDA."""
    chave = (ambiente.get(VARIAVEL_CHAVE) or "").strip()
    if not chave:
        raise ConfiguracaoInvalida(
            f"Informe a chave da API do Gemini em {VARIAVEL_CHAVE}: na linha {VARIAVEL_CHAVE}=... do arquivo .env "
            f"na raiz do projeto ou na variável de ambiente da sessão (PowerShell: $env:{VARIAVEL_CHAVE} = "
            f"Read-Host \"Chave do Gemini\"; assim a chave não vai para o histórico de comandos)."
        )
    saida = Path(ambiente.get("CHATBOT_SAIDA") or SAIDA_PADRAO)
    url_api = (ambiente.get("CATALOGO_API_URL") or URL_API_PADRAO).strip().rstrip("/")
    partes = urlsplit(url_api)
    if partes.scheme.lower() not in ("http", "https") or not partes.netloc:
        raise ConfiguracaoInvalida(
            f"CATALOGO_API_URL precisa ser um endereço http ou https (ex.: {URL_API_PADRAO}); recebido: {url_api!r}"
        )
    return Configuracao(
        chave_llm=chave,
        modelo=(ambiente.get("CHATBOT_MODELO") or MODELO_PADRAO).strip(),
        url_api=url_api,
        pasta_saida=saida if saida.is_absolute() else RAIZ_PROJETO / saida,
    )
