"""Identificação do usuário pelo código, sem LLM: nome não vazio e telefone com 10 ou 11 dígitos."""

from chatbot_vendas.identificacao import Identificacao, extrair_identificacao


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


def test_pedido_junto_da_identificacao_nao_vira_nome():
    assert extrair_identificacao("Ana, 11 98888-7777. Preciso de uma bronzina do Frontier 2008") == Identificacao(
        "Ana", "11988887777", False)


def test_apresentacao_depois_de_saudacao():
    assert extrair_identificacao("Bom dia, sou o Carlos, 11 98888-7777").nome == "Carlos"


def test_nome_limitado_a_cinco_palavras():
    assert extrair_identificacao("Ana Maria de Souza Lima Pereira 11988887777").nome == "Ana Maria de Souza Lima"
