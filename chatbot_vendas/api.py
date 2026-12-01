"""Cliente da API v1 (GET e o POST de peças), com transporte injetável: urllib em produção, TestClient nos testes."""

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping
from typing import Any, Protocol

from chatbot_vendas.erros import FalhaTecnica



class Transporte(Protocol):
    """GET com `parametros` na URL; com `corpo` (JSON), POST. O GET é chamado sem o corpo."""

    def __call__(self, caminho: str, parametros: Mapping[str, str | int],
                 corpo: Any | None = None) -> tuple[int, Any]: ...


def transporte_urllib(url_base: str, tempo_limite: float = 10.0) -> Transporte:
    """GET (ou POST, com corpo) em url_base + caminho. Status de erro HTTP é devolvido; rede ou JSON inválido
    levantam FalhaTecnica."""

    def transporte(caminho: str, parametros: Mapping[str, str | int], corpo: Any | None = None) -> tuple[int, Any]:
        url = f"{url_base.rstrip('/')}{caminho}"
        if parametros:
            url = f"{url}?{urllib.parse.urlencode(parametros)}"
        requisicao = urllib.request.Request(url)
        if corpo is not None:
            requisicao = urllib.request.Request(url, data=json.dumps(corpo, ensure_ascii=False).encode("utf-8"),
                                                headers={"Content-Type": "application/json; charset=utf-8"},
                                                method="POST")
        try:
            with urllib.request.urlopen(requisicao, timeout=tempo_limite) as resposta:  # noqa: S310 (URL da configuração)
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
    """As rotas da API v1 que o chatbot usa. Devolve o envelope JSON inteiro."""

    def __init__(self, transporte: Transporte) -> None:
        self._transporte = transporte

    def _get(self, caminho: str, **parametros: str | int | None) -> dict[str, Any]:
        enviados = {chave: valor for chave, valor in parametros.items() if valor is not None}
        return self._conferir(caminho, *self._transporte(caminho, enviados))

    @staticmethod
    def _conferir(caminho: str, status: int, corpo: Any) -> dict[str, Any]:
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

    def pecas(self, codigos_aplicacao: list[int]) -> dict[str, Any]:
        """POST /v1/veiculos/pecas: as peças vinculadas a qualquer uma das aplicações."""
        caminho = "/v1/veiculos/pecas"
        return self._conferir(caminho, *self._transporte(caminho, {}, {"codigos_aplicacao": list(codigos_aplicacao)}))
