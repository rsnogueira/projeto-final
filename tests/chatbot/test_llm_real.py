"""Gemini real: só roda com GEMINI_API_KEY (.env ou sessão) e CHATBOT_TESTE_LLM_REAL=1 na sessão.

Nunca roda na suíte padrão, que não usa rede: a trava CHATBOT_TESTE_LLM_REAL não é lida do .env.
"""

import os

import pytest

from chatbot_vendas.config import MODELO_PADRAO, ler_ambiente
from chatbot_vendas.interpretacao import InterpretadorGemini

AMBIENTE = ler_ambiente(os.environ)

pytestmark = [
    pytest.mark.llm_real,
    pytest.mark.skipif(
        not (AMBIENTE.get("GEMINI_API_KEY") and os.environ.get("CHATBOT_TESTE_LLM_REAL") == "1"),
        reason="teste com o Gemini real: defina GEMINI_API_KEY (.env ou sessão) e CHATBOT_TESTE_LLM_REAL=1",
    ),
]


def test_pedido_frontier_2008():
    interpretador = InterpretadorGemini(AMBIENTE["GEMINI_API_KEY"], AMBIENTE.get("CHATBOT_MODELO") or MODELO_PADRAO)
    resultado = interpretador.interpretar("Preciso de uma bronzina do Frontier 2008.", "estado=LIVRE; dados={}")
    assert resultado.compreensivel
    veiculo = resultado.veiculos[0]
    assert "frontier" in (veiculo.modelo or "").lower()
    assert veiculo.ano == "2008"
    assert any("bronzina" in p.nome.lower() for p in veiculo.pecas + resultado.pecas_gerais)
