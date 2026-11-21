"""Fixtures do chatbot: a API v1 em processo (TestClient) como transporte, sem rede."""

from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from chatbot_pecas.erros import FalhaTecnica
from orcamento_pecas.api.app import criar_app


class TransporteTestClient:
    """Adapta o TestClient ao Transporte do chatbot e guarda cada resposta (para a conferência JSON × TXT)."""

    def __init__(self, cliente: TestClient) -> None:
        self._cliente = cliente
        self.chamadas: list[tuple[str, dict[str, Any]]] = []
        self.respostas: list[dict[str, Any]] = []

    def __call__(self, caminho: str, parametros: Mapping[str, str | int]) -> tuple[int, Any]:
        self.chamadas.append((caminho, dict(parametros)))
        resposta = self._cliente.get(caminho, params=dict(parametros))
        corpo = resposta.json()
        if resposta.status_code == 200 and isinstance(corpo, dict):
            self.respostas.append(corpo)
        return resposta.status_code, corpo


@pytest.fixture
def transporte_api(banco_real: Path):
    with TestClient(criar_app(banco_real)) as cliente:
        yield TransporteTestClient(cliente)


@pytest.fixture
def transporte_falho():
    def transporte(caminho: str, parametros: Mapping[str, str | int]) -> tuple[int, Any]:
        raise FalhaTecnica(f"falha simulada em {caminho}")

    return transporte
