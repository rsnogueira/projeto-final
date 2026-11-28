"""Cliente da API v1 (somente GET), com transporte injetável: urllib em produção, TestClient nos testes."""

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any

from chatbot_vendas.erros import FalhaTecnica

Transporte = Callable[[str, Mapping[str, str | int]], tuple[int, Any]]


def transporte_urllib(url_base: str, tempo_limite: float = 10.0) -> Transporte:
    """GET em url_base + caminho. Status de erro HTTP é devolvido; rede ou JSON inválido levantam FalhaTecnica."""

    def transporte(caminho: str, parametros: Mapping[str, str | int]) -> tuple[int, Any]:
        url = f"{url_base.rstrip('/')}{caminho}"
        if parametros:
            url = f"{url}?{urllib.parse.urlencode(parametros)}"
        try:
            with urllib.request.urlopen(url, timeout=tempo_limite) as resposta:  # noqa: S310 (URL da configuração)
                status, bruto = resposta.status, resposta.read()
        except urllib.error.HTTPError as erro:
            status, bruto = erro.code, erro.read()
        except (urllib.error.URLError, TimeoutError, OSError) as erro:
            raise FalhaTecnica(f"API inacessível em {url_base}: {erro}") from erro
        try:
            return status, json.loads(bruto.decode("utf-8")) if bruto else None
        except (UnicodeDecodeError, json.JSONDecodeError) as erro:
            raise FalhaTecnica(f"resposta não é JSON em {caminho}") from erro

    return transporte


class ClienteApi:
    """As rotas da API v1 que o chatbot usa na v2. Devolve o envelope JSON inteiro."""

    def __init__(self, transporte: Transporte) -> None:
        self._transporte = transporte

    def _get(self, caminho: str, **parametros: str | int | None) -> dict[str, Any]:
        enviados = {chave: valor for chave, valor in parametros.items() if valor is not None}
        status, corpo = self._transporte(caminho, enviados)
        if status >= 400 or not isinstance(corpo, dict):
            raise FalhaTecnica(f"API devolveu status {status} em {caminho}")
        return corpo

    def saude(self) -> dict[str, Any]:
        return self._get("/v1/saude")

    def motorizacoes(self, modelo: str, ano: int, fabricante: str | None = None,
                     combustivel: str | None = None) -> dict[str, Any]:
        return self._get("/v1/veiculos/motorizacoes", modelo=modelo, ano=ano, fabricante=fabricante,
                         combustivel=combustivel)

    def fabricantes(self) -> dict[str, Any]:
        return self._get("/v1/fabricantes")

    def veiculos(self, modelo: str) -> dict[str, Any]:
        return self._get("/v1/veiculos", modelo=modelo)
