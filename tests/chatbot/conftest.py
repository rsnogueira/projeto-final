"""Fixtures do chatbot: a API v1 em processo (TestClient) como transporte, sem rede, e a fábrica de conversas."""

import shutil
import sqlite3
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from apoio_chatbot import IDENTIFICACAO, InterpretadorFalso
from fastapi.testclient import TestClient

from chatbot_vendas.erros import FalhaTecnica
from catalogo_pecas.api.app import criar_app


class TransporteTestClient:
    """Adapta o TestClient ao Transporte do chatbot e guarda cada resposta (para a conferência JSON × TXT)."""

    def __init__(self, cliente: TestClient) -> None:
        self._cliente = cliente
        self.chamadas: list[tuple[str, dict[str, Any]]] = []
        self.respostas: list[dict[str, Any]] = []

    def __call__(self, caminho: str, parametros: Mapping[str, str | int], corpo: Any | None = None) -> tuple[int, Any]:
        if corpo is None:
            self.chamadas.append((caminho, dict(parametros)))
            resposta = self._cliente.get(caminho, params=dict(parametros))
        else:  # POST: a chamada guarda o corpo
            self.chamadas.append((caminho, dict(corpo)))
            resposta = self._cliente.post(caminho, json=corpo)
        corpo = resposta.json()
        if resposta.status_code == 200 and isinstance(corpo, dict):
            self.respostas.append(corpo)
        return resposta.status_code, corpo


BANCO_REAL = Path(__file__).resolve().parents[2] / "Database" / "SQLite" / "db_proj_final.db"


@pytest.fixture(scope="session")
def banco_real_precificado(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Cópia da base real, em diretório temporário, em que as peças sem preço recebem preço (1.0) e quantidade (999).

    Desde 2026-12-06 a API não mostra peças sem preço na busca por veículo, e as bronzinas da base real não têm
    preço. As conversas que testam o fluxo do pedido com bronzinas usam esta cópia; a regra real fica nos testes da
    API, de estoque (test_fluxo_estoque.py) e do TXT. A base real nunca é alterada."""
    if not BANCO_REAL.exists():
        pytest.skip(f"base real ausente: {BANCO_REAL}")
    destino = tmp_path_factory.mktemp("base_precificada") / "db_proj_final.db"
    shutil.copyfile(BANCO_REAL, destino)
    conexao = sqlite3.connect(destino)
    try:
        conexao.execute("UPDATE PRODUTO SET PrecoProduto = ?, QtdProduto = ? WHERE PrecoProduto IS NULL", (1.0, 999))
        conexao.commit()
    finally:
        conexao.close()
    return destino


@pytest.fixture
def transporte_api_precificado(banco_real_precificado: Path):
    with TestClient(criar_app(banco_real_precificado)) as cliente:
        yield TransporteTestClient(cliente)


@pytest.fixture
def transporte_api(banco_real: Path):
    with TestClient(criar_app(banco_real)) as cliente:
        yield TransporteTestClient(cliente)


@pytest.fixture
def transporte_falho():
    def transporte(caminho: str, parametros: Mapping[str, str | int], corpo: Any | None = None) -> tuple[int, Any]:
        raise FalhaTecnica(f"falha simulada em {caminho}")

    return transporte


@pytest.fixture
def nova_conversa(tmp_path: Path, transporte_api):
    """Fábrica de conversas; por padrão já identificadas (M1, M2, identificação e M3 consumidos)."""
    from chatbot_vendas.api import ClienteApi
    from chatbot_vendas.fluxo import Conversa
    from chatbot_vendas.registro import Registro

    def fabrica(roteiro: dict, transporte=None, confirmador=None, identificar: bool = True):
        interpretador = InterpretadorFalso(roteiro)
        conversa = Conversa(interpretador, ClienteApi(transporte or transporte_api),
                            Registro(tmp_path / "chat", agora=lambda: datetime(2026, 11, 21, 10, 0, 0)), confirmador)
        conversa.interpretador_falso = interpretador
        if identificar:
            conversa.iniciar()
            conversa.responder(IDENTIFICACAO)
        return conversa

    return fabrica
