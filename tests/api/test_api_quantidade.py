"""Quantidade disponível (PRODUTO.QtdProduto) nas rotas de peças, sobre a base real."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from catalogo_pecas.api.app import criar_app

pytestmark = pytest.mark.base_real


@pytest.fixture
def api(banco_real: Path):
    with TestClient(criar_app(banco_real)) as cliente:
        yield cliente


@pytest.mark.parametrize(("codigo", "quantidade"), [(1337, 189), (1338, 0)])
def test_detalhe_do_produto(api, codigo, quantidade):
    campo = api.get(f"/v1/pecas/{codigo}").json()["dados"]["quantidade_disponivel"]
    assert campo["normalizado"] == quantidade and campo["original"] == quantidade
    assert campo["evidencia"] == {"tabela": "PRODUTO", "chave": {"CodigoProduto": codigo}, "coluna": "QtdProduto",
                                  "valor_original": quantidade}


def test_pecas_das_aplicacoes(api):
    dados = api.post("/v1/veiculos/pecas", json={"codigos_aplicacao": [15568]}).json()["dados"]
    por_codigo = {p["codigo_produto"]: p["quantidade_disponivel"]["normalizado"] for p in dados}
    assert por_codigo[5329] == 196 and por_codigo[5330] == 87 and por_codigo[4888] == 0


def test_swagger_documenta_o_campo(api):
    esquema = api.get("/openapi.json").json()["components"]["schemas"]["Produto"]
    assert "quantidade_disponivel" in esquema["required"]
    assert "QtdProduto" in esquema["properties"]["quantidade_disponivel"]["description"]
