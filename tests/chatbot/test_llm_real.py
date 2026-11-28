"""Gemini real: só roda com GEMINI_API_KEY e CHATBOT_TESTE_LLM_REAL=1 (nunca na suíte padrão, que não usa rede)."""

import os

import pytest

from chatbot_vendas.interpretacao import InterpretadorGemini

pytestmark = [
    pytest.mark.llm_real,
    pytest.mark.skipif(
        not (os.environ.get("GEMINI_API_KEY") and os.environ.get("CHATBOT_TESTE_LLM_REAL") == "1"),
        reason="teste com o Gemini real: defina GEMINI_API_KEY e CHATBOT_TESTE_LLM_REAL=1",
    ),
]


def test_pedido_frontier_2008():
    interpretador = InterpretadorGemini(os.environ["GEMINI_API_KEY"],
                                        os.environ.get("CHATBOT_MODELO", "gemini-3.5-flash-lite"))
    resultado = interpretador.interpretar("Preciso de uma bronzina do Frontier 2008.", "estado=LIVRE; dados={}")
    assert resultado.compreensivel
    veiculo = resultado.veiculos[0]
    assert "frontier" in (veiculo.modelo or "").lower()
    assert veiculo.ano == "2008"
    assert any("bronzina" in p.nome.lower() for p in veiculo.pecas + resultado.pecas_gerais)
