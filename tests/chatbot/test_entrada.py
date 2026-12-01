"""Limpeza da entrada do usuário: sem caracteres de controle nem invisíveis de formatação (terminal e TXT)."""

import pytest
from apoio_chatbot import interp

from chatbot_vendas.entrada import limpar_entrada
from chatbot_vendas.mensagens import MENSAGENS as M


def test_remove_escape():
    assert limpar_entrada("FRONT\x1b[31mIER") == "FRONT[31mIER"


def test_remove_bom_e_bidi():
    assert limpar_entrada("﻿Ana‮") == "Ana"
    assert limpar_entrada("Fron​tier") == "Frontier"


def test_tabulacao_vira_espaco_e_pontas_saem():
    assert limpar_entrada("  bronzina\tdo March  ") == "bronzina do March"


def test_acentos_preservados():
    assert limpar_entrada("válvulas e anéis de pistão") == "válvulas e anéis de pistão"


def test_so_controle_vira_vazia():
    assert limpar_entrada("\x1b\x07") == ""


@pytest.mark.base_real
def test_so_controle_na_conversa_m4_sem_llm(nova_conversa):
    conversa = nova_conversa({})
    assert conversa.responder("\x1b\x07") == [M["M4"]]
    assert conversa.interpretador_falso.chamadas == []


@pytest.mark.base_real
def test_txt_sem_controle(nova_conversa):
    conversa = nova_conversa({"oi[2J": interp("saudacao")})
    assert conversa.responder("oi\x1b[2J") == [M["M3"]]
    texto = conversa.encerrar().read_text(encoding="utf-8-sig")
    assert "\x1b" not in texto
    assert "Usuário: oi[2J" in texto


def test_limpar_saida_mantem_quebra_de_linha():
    from chatbot_vendas.entrada import limpar_saida

    assert limpar_saida("lista?\n1. A\r\x1b[2J\u2028\u202e") == "lista?\n1. A[2J"
