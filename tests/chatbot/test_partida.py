"""Partida comum ao terminal e à web: configuração, API no ar e fábrica de conversas."""

import pytest
from apoio_chatbot import InterpretadorFalso

from chatbot_vendas.erros import ConfiguracaoInvalida, FalhaTecnica
from chatbot_vendas.fluxo import Conversa
from chatbot_vendas.partida import COMANDO_API, preparar


def test_sem_chave_levanta_configuracao_invalida():
    with pytest.raises(ConfiguracaoInvalida, match="GEMINI_API_KEY"):
        preparar({})


def test_api_fora_do_ar_diz_como_subir(tmp_path, transporte_falho):
    with pytest.raises(FalhaTecnica) as erro:
        preparar({"GEMINI_API_KEY": "x", "CHATBOT_SAIDA": str(tmp_path)}, transporte=transporte_falho)
    assert str(erro.value) == f"A API não respondeu em http://127.0.0.1:8000. Suba-a com: {COMANDO_API}"


@pytest.mark.base_real
def test_fabrica_cria_uma_conversa_nova_a_cada_chamada(tmp_path, transporte_api):
    config, fabrica = preparar({"GEMINI_API_KEY": "x", "CHATBOT_SAIDA": str(tmp_path)},
                               transporte=transporte_api, interpretador=InterpretadorFalso({}))
    primeira, segunda = fabrica(), fabrica()
    assert isinstance(primeira, Conversa) and isinstance(segunda, Conversa) and primeira is not segunda
    assert config.pasta_saida == tmp_path
