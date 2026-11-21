"""Identificação do usuário pelo código, sem LLM: nome não vazio e telefone com 10 ou 11 dígitos."""

from chatbot_pecas.identificacao import Identificacao, extrair_identificacao


def test_nome_e_telefone_com_mascara():
    assert extrair_identificacao("Ana Exemplo, (11) 90000-0000") == Identificacao("Ana Exemplo", "11900000000", False)


def test_frase_livre():
    assert extrair_identificacao("Meu nome é Ana e meu telefone é 11 90000-0000") == Identificacao(
        "Ana", "11900000000", False)


def test_so_nome():
    assert extrair_identificacao("Ana") == Identificacao("Ana", None, False)


def test_telefone_invalido():
    assert extrair_identificacao("Ana 1234") == Identificacao("Ana", None, True)


def test_so_telefone():
    assert extrair_identificacao("1190000-0000") == Identificacao(None, "11900000000", False)
