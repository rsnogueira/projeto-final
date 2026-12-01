"""Regra P17 (decisão do usuário): havendo confiança alta, descarta as aplicações de confiança baixa."""

import pytest

from chatbot_vendas.api import ClienteApi
from chatbot_vendas.selecao import aplicar_p17, descricao_aplicacao


def _dados(transporte, modelo: str, ano: int) -> dict:
    return ClienteApi(transporte).motorizacoes(modelo, ano)["dados"]


@pytest.mark.base_real
def test_livina_2013(transporte_api):
    dados = _dados(transporte_api, "livina", 2013)
    resultado = aplicar_p17(dados)
    assert [c["chave_motor"] for c in resultado.candidatos] == ["MR18DE|1.8|16V|L4|DOHC"]
    unico = resultado.candidatos[0]
    assert unico["codigos_aplicacao"] == [15568]
    assert unico["combustiveis"] == ["FLEX"]
    assert [o["evidencia"]["chave"]["CodigoAplicacao"] for o in unico["motorizacoes_originais"]] == [15568]
    assert sorted(resultado.descartadas) == [15569, 34564]
    assert resultado.somente_baixa is False
    assert descricao_aplicacao(dados, 15568) == "LIVINA SL AUTO FLEX"


@pytest.mark.base_real
def test_grand_livina_2013_sem_mudanca(transporte_api):
    resultado = aplicar_p17(_dados(transporte_api, "grand livina", 2013))
    assert len(resultado.candidatos) == 2
    assert resultado.descartadas == []


@pytest.mark.base_real
def test_frontier_2008_sem_mudanca(transporte_api):
    dados = _dados(transporte_api, "frontier", 2008)
    resultado = aplicar_p17(dados)
    assert resultado.candidatos == dados["candidatos"]
    assert resultado.descartadas == []


def test_somente_baixa():
    dados = {
        "candidatos": [{"chave_motor": "X|1.0|8V|L4|SOHC", "codigos_aplicacao": [1], "combustiveis": ["FLEX"],
                        "motorizacoes_originais": [{"original": "X 1.0", "evidencia": {"chave": {"CodigoAplicacao": 1}}}]}],
        "aplicacoes": [{"codigo_aplicacao": 1, "correspondencia": {"tipo": "palavra_interna", "confianca": "baixa"},
                        "combustivel": {"normalizado": "FLEX"}, "descricao": {"normalizado": "GRAND X"}}],
    }
    resultado = aplicar_p17(dados)
    assert resultado.somente_baixa is True
    assert resultado.candidatos == dados["candidatos"]
    assert resultado.descartadas == []
