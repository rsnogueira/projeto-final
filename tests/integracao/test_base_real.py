"""Validação real controlada (casos V1 a V7) contra Database/SQLite/db_proj_final.db, somente leitura.

Os valores esperados foram levantados no perfil da base de 2026-11-10 (SHA-256 abaixo). Se a base mudar,
o teste V7 falha primeiro: os demais valores precisam ser levantados de novo, nunca ajustados às cegas.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from catalogo_pecas.api.app import criar_app
from catalogo_pecas.config import CAMINHO_BANCO_PADRAO as BANCO_REAL
from catalogo_pecas.dados.conexao import sha256_arquivo

pytestmark = pytest.mark.base_real

SHA256_BASE_VALIDADA = "1ef1cc157e5f51991d275c0898831059158263d3c77b7c13f7aa8420ef287f92"
CHAVES_FRONTIER_2008 = {
    "4.07 TCE SPRINT|2.8|12V|L4|SOHC",
    "SPRINT EURO 3|2.8|12V|L4|SOHC",
    "YD25ETI|2.5|16V|L4|DOHC",
    "YD25 SELL|2.5|16V|?|?",
    "YD25DDTI+YD25ETI|2.5|16V|L4|DOHC",
    "M9T|2.3|16V|L4|DOHC",
}


@pytest.fixture(scope="module")
def sha_antes() -> str:
    if not BANCO_REAL.exists():
        pytest.skip(f"base real ausente: {BANCO_REAL}")
    return sha256_arquivo(BANCO_REAL)


@pytest.fixture(scope="module")
def cliente(sha_antes):
    with TestClient(criar_app(BANCO_REAL)) as cliente:
        yield cliente


def _alerta(corpo, codigo):
    return next(a for a in corpo["alertas"] if a["codigo"] == codigo)


def test_v1_frontier_2008_motorizacoes(cliente):
    corpo = cliente.get("/v1/veiculos/motorizacoes", params={"modelo": "frontier", "ano": 2008}).json()
    assert len(corpo["dados"]["aplicacoes"]) == 14
    assert corpo["dados"]["identificado"] is False
    assert {c["chave_motor"] for c in corpo["dados"]["candidatos"]} == CHAVES_FRONTIER_2008
    assert any(e["chave"] == {"CodigoAplicacao": 31393} for e in _alerta(corpo, "ANO_FIM_AUSENTE")["evidencias"])
    assert any(e["chave"] == {"CodigoAplicacao": 36311} for e in _alerta(corpo, "MOTORIZACAO_COMPOSTA")["evidencias"])
    assert "MOTOR_NAO_IDENTIFICADO" in {a["codigo"] for a in corpo["alertas"]}


def test_v2_kicks_2018_combustiveis(cliente):
    corpo = cliente.get("/v1/veiculos/combustiveis", params={"modelo": "kicks", "ano": 2018}).json()
    assert corpo["dados"] == ["FLEX", "GASOLINA"]
    assert _alerta(corpo, "COMBUSTIVEL_CONFLITANTE")["contexto"]["chaves_motor"] == ["HR16DE|1.6|16V|L4|DOHC"]
    assert "MULTIPLOS_COMBUSTIVEIS" in {a["codigo"] for a in corpo["alertas"]}


def test_v3_bronzinas_da_aplicacao_35368(cliente):
    corpo = cliente.get("/v1/veiculos/35368/pecas", params={"grupo": 39}).json()
    # regra do usuário (2026-12-06): as bronzinas não têm preço e ficam fora da busca, listadas no alerta
    assert corpo["dados"] == []
    assert set(_alerta(corpo, "PRODUTOS_SEM_PRECO_OCULTOS")["contexto"]["codigos_produto"]) == {6809, 6810, 6811, 11837, 11838, 11839}
    assert "PECAS_NAO_ENCONTRADAS" in corpo["revisao_humana"]["motivos"]
    assert corpo["revisao_humana"]["necessaria"] is True


def test_v4_frontier_2008_combustivel_unico(cliente):
    corpo = cliente.get("/v1/veiculos/combustiveis", params={"modelo": "frontier", "ano": 2008}).json()
    assert corpo["dados"] == ["DIESEL"]


def test_combustiveis_march_2013_somente_flex(cliente):
    corpo = cliente.get("/v1/veiculos/combustiveis", params={"modelo": "MARCH", "ano": 2013}).json()
    assert corpo["dados"] == ["FLEX"]


def test_v5_modelo_inexistente(cliente):
    corpo = cliente.get("/v1/veiculos/motorizacoes", params={"modelo": "xyz", "ano": 2008}).json()
    assert corpo["dados"]["aplicacoes"] == []
    assert {"FRONTIER", "KICKS"} <= set(_alerta(corpo, "MODELO_NAO_ENCONTRADO")["contexto"]["modelos_disponiveis"])


def test_v6_fabricante_sem_veiculos(cliente):
    corpo = cliente.get("/v1/veiculos/motorizacoes", params={"fabricante": "fiat", "modelo": "uno", "ano": 2010}).json()
    assert [a["codigo"] for a in corpo["alertas"]] == ["FABRICANTE_SEM_VEICULOS"]


def test_v7_base_inalterada(cliente, sha_antes):
    assert sha_antes == SHA256_BASE_VALIDADA, "a base mudou: levante de novo os valores esperados de V1 a V6"
    assert cliente.get("/v1/saude").json()["sha256"] == SHA256_BASE_VALIDADA
    assert sha256_arquivo(BANCO_REAL) == SHA256_BASE_VALIDADA


def test_v8_pecas_por_chave_de_motor(cliente):
    """Caminho do chatbot: motor identificado (chave) → bronzinas. Perfil: só 35368 e 35369 têm bronzinas YD25ETI."""
    corpo = cliente.get(
        "/v1/pecas", params={"modelo": "frontier", "ano": 2008, "grupo": 39, "chave_motor": "YD25ETI|2.5|16V|L4|DOHC"}
    ).json()
    assert corpo["dados"] == []  # as bronzinas do YD25ETI não têm preço (regra de 2026-12-06)
    assert set(_alerta(corpo, "PRODUTOS_SEM_PRECO_OCULTOS")["contexto"]["codigos_produto"]) == {6809, 6810, 6811, 11837, 11838, 11839}
    assert "MOTOR_NAO_IDENTIFICADO" not in {a["codigo"] for a in corpo["alertas"]}
    assert corpo["revisao_humana"]["motivos"] == ["PECAS_NAO_ENCONTRADAS"]


def test_v9_kicks_gasolina_mantem_conflito_e_sinaliza_lista_vazia(cliente):
    """Regressão C1 + I1 (revisão final): o filtro de combustível não esconde o conflito; lista vazia tem alerta."""
    corpo = cliente.get("/v1/pecas", params={"modelo": "kicks", "ano": 2018, "combustivel": "gasolina", "grupo": 39}).json()
    assert corpo["total"] == 0
    assert {"COMBUSTIVEL_CONFLITANTE", "PECAS_NAO_ENCONTRADAS"} <= set(corpo["revisao_humana"]["motivos"])
    motor = cliente.get("/v1/veiculos/motorizacoes", params={"modelo": "kicks", "ano": 2018, "combustivel": "gasolina"}).json()
    assert motor["dados"]["identificado"] is True
    assert "COMBUSTIVEL_CONFLITANTE" in motor["revisao_humana"]["motivos"]


def test_v10_pathfinder_2015_sem_bronzina_e_sinalizado(cliente):
    """Regressão I1 (revisão final): motor único, mas nenhuma bronzina vinculada."""
    corpo = cliente.get("/v1/pecas", params={"modelo": "pathfinder", "ano": 2015, "grupo": 39}).json()
    assert corpo["total"] == 0
    assert "PECAS_NAO_ENCONTRADAS" in corpo["revisao_humana"]["motivos"]


def test_v6_pecas_de_lista_de_aplicacoes_e_a_uniao(cliente):
    corpo = cliente.post("/v1/veiculos/pecas", json={"codigos_aplicacao": [35368, 15365], "grupo": 39}).json()
    esperado = set()
    for codigo in (35368, 15365):
        esperado |= {p["codigo_produto"] for p in cliente.get(f"/v1/veiculos/{codigo}/pecas", params={"grupo": 39}).json()["dados"]}
    assert {p["codigo_produto"] for p in corpo["dados"]} == esperado
    assert {6809, 6810, 6811, 11837, 11838, 11839} <= set(_alerta(corpo, "PRODUTOS_SEM_PRECO_OCULTOS")["contexto"]["codigos_produto"])
