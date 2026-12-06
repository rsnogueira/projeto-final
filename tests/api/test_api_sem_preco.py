"""Peças sem preço fora das buscas por veículo (regra do usuário, 2026-12-06), sobre a base real."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from catalogo_pecas.api.app import criar_app

pytestmark = pytest.mark.base_real


@pytest.fixture
def api(banco_real: Path):
    with TestClient(criar_app(banco_real)) as cliente:
        yield cliente


def _alerta(resposta: dict, codigo: str) -> dict | None:
    return next((a for a in resposta["alertas"] if a["codigo"] == codigo), None)


def test_livina_so_com_pecas_com_preco(api):
    resposta = api.post("/v1/veiculos/pecas", json={"codigos_aplicacao": [15568]}).json()
    assert len(resposta["dados"]) == 6  # 4 guias e 2 válvulas; as outras 12 não têm preço
    assert all(p["preco"]["original"] is not None for p in resposta["dados"])
    assert not any(p["numero_produto"]["original"].startswith("#NAC_") for p in resposta["dados"])
    assert len(_alerta(resposta, "PRODUTOS_SEM_PRECO_OCULTOS")["contexto"]["codigos_produto"]) == 12


def test_sentra_sem_nenhuma_peca_com_preco(api):
    resposta = api.post("/v1/veiculos/pecas", json={"codigos_aplicacao": [34568, 34569, 34570]}).json()
    assert resposta["dados"] == []
    assert _alerta(resposta, "PECAS_NAO_ENCONTRADAS") and _alerta(resposta, "PRODUTOS_SEM_PRECO_OCULTOS")


def test_detalhe_da_bronzina_sem_preco_continua(api):
    assert api.get("/v1/pecas/6809").json()["dados"]["preco"]["original"] is None


def test_swagger_explica_a_regra_nas_buscas(api):
    caminhos = api.get("/openapi.json").json()["paths"]
    for rota, metodo in (("/v1/veiculos/pecas", "post"), ("/v1/veiculos/{codigo_aplicacao}/pecas", "get"), ("/v1/pecas", "get")):
        assert "PRODUTOS_SEM_PRECO_OCULTOS" in caminhos[rota][metodo]["description"]
    assert "PRODUTOS_SEM_PRECO_OCULTOS" not in caminhos["/v1/pecas/{codigo_produto}"]["get"]["description"]
