"""Entrada do usuário na conversa: limite de tamanho (M25) e mascaramento ampliado antes da LLM."""

import pytest
from apoio_chatbot import interp, veic

from chatbot_vendas.fluxo import LIMITE_MENSAGEM
from chatbot_vendas.mensagens import MENSAGENS as M

pytestmark = pytest.mark.base_real

FRONTIER = "bronzina do Frontier 2008"


def _texto(tamanho: int) -> str:
    base = "oi "
    return (base + "x" * tamanho)[:tamanho]


def test_limite_exato(nova_conversa):
    assert LIMITE_MENSAGEM == 500
    no_limite, acima = _texto(500), _texto(501)
    conversa = nova_conversa({no_limite: interp("saudacao")})
    assert conversa.responder(no_limite) == [M["M3"]]
    chamadas = len(conversa.interpretador_falso.chamadas)
    assert conversa.responder(acima) == [M["M25"]]
    assert len(conversa.interpretador_falso.chamadas) == chamadas


def test_longa_na_identificacao(nova_conversa):
    conversa = nova_conversa({}, identificar=False)
    conversa.iniciar()
    assert conversa.responder("A" * 600) == [M["M25"]]
    assert conversa.estado == "IDENTIFICACAO"


def test_cpf_nao_vai_para_llm(nova_conversa):
    mascarado = "meu CPF é [CPF], quero bronzina do Frontier 2008"
    conversa = nova_conversa({mascarado: interp(veiculos=[veic("Frontier", "2008", pecas=["bronzina"])])})
    conversa.responder("meu CPF é 123.456.789-00, quero bronzina do Frontier 2008")
    enviado = " ".join(texto + contexto for texto, contexto in conversa.interpretador_falso.chamadas)
    assert "123.456" not in enviado and "[CPF]" in enviado


def test_tres_longas_na_lista_m20(nova_conversa):
    conversa = nova_conversa({FRONTIER: interp(veiculos=[veic("Frontier", "2008", pecas=["bronzina"])])})
    conversa.responder(FRONTIER)
    longa = "x" * 600
    assert conversa.responder(longa) == [M["M25"]]
    assert conversa.responder(longa) == [M["M25"]]
    assert conversa.responder(longa) == [M["M20"]]
