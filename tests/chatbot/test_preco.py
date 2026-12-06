"""Preço de venda da opção (PrecoProduto e QtdEmbalagem) e os textos em reais, sem LLM."""

from decimal import Decimal

import pytest

from chatbot_vendas.realizar_pedido.busca_pecas import Opcao
from chatbot_vendas.realizar_pedido.preco import (
    PrecoVenda,
    descrever_quantidade,
    preco_da_opcao,
    reais,
)


def _produto(codigo: int, preco, embalagem, numero: str = "11.785.080") -> dict:
    normalizado = None
    if preco is not None:
        try:
            normalizado = str(Decimal(str(preco)))
        except ArithmeticError:
            normalizado = None
    return {
        "codigo_produto": codigo,
        "numero_produto": {"original": numero, "normalizado": numero, "evidencia": {}},
        "preco": {"original": preco, "normalizado": normalizado,
                  "evidencia": {"tabela": "PRODUTO", "chave": {"CodigoProduto": codigo}, "coluna": "PrecoProduto",
                                "valor_original": preco}},
        "qtd_embalagem": {"original": embalagem,
                          "normalizado": embalagem if isinstance(embalagem, int) else None,
                          "evidencia": {"tabela": "PRODUTO", "chave": {"CodigoProduto": codigo},
                                        "coluna": "QtdEmbalagem", "valor_original": embalagem}},
    }


def _opcao(*produtos: dict) -> Opcao:
    return Opcao(descricao="GUIA DE VALVULA", numero="11.785.080", produtos=tuple(produtos))


@pytest.mark.parametrize(("valor", "texto"), [
    ("9.12", "R$ 9,12"), ("104.66", "R$ 104,66"), ("1234.5", "R$ 1.234,50"), ("1000000", "R$ 1.000.000,00"),
    ("0.5", "R$ 0,50"), ("449.61", "R$ 449,61"),
])
def test_reais(valor, texto):
    assert reais(Decimal(valor)) == texto


def test_preco_por_unidade():
    preco = preco_da_opcao(_opcao(_produto(5751, 449.61, 1)))
    assert preco == PrecoVenda(valor=Decimal("449.61"), embalagem=1, codigo_produto=5751,
                               evidencias=[_produto(5751, 449.61, 1)["preco"]["evidencia"],
                                           _produto(5751, 449.61, 1)["qtd_embalagem"]["evidencia"]])
    assert preco.conjunto is False
    assert preco.texto_lista() == "R$ 449,61 a unidade"
    assert preco.total(3) == Decimal("1348.83")


def test_preco_por_conjunto():
    preco = preco_da_opcao(_opcao(_produto(1889, 9.12, 24)))
    assert preco is not None and preco.conjunto is True and preco.embalagem == 24
    assert preco.texto_lista() == "R$ 9,12 o conjunto de 24 peças"
    assert preco.total(2) == Decimal("18.24")  # 2 conjuntos × preço do conjunto (conjunto indivisível)


def test_par_com_nac_sem_preco_usa_o_codigo_com_preco():
    """O #NAC_ sem preço (nulo na base) não conta; vale o código com preço."""
    preco = preco_da_opcao(_opcao(_produto(1889, 9.12, 24), _produto(9999, None, 24, "#NAC_11.785.080")))
    assert preco is not None and preco.codigo_produto == 1889


@pytest.mark.parametrize("produtos", [
    [_produto(1, None, 24)],                              # nenhum preço
    [_produto(1, "abc", 24)],                             # preço não numérico (PRECO_AUSENTE)
    [_produto(1, 0, 24)],                                 # zerado (PRECO_SUSPEITO)
    [_produto(1, -3.5, 24)],                              # negativo (PRECO_SUSPEITO)
    [_produto(1, 9.12, 24), _produto(2, 9.57, 24)],       # par com preços diferentes
    [_produto(1, 9.12, None)],                            # QtdEmbalagem ausente
    [_produto(1, 9.12, 0)],                               # QtdEmbalagem zero
    [_produto(1, 9.12, -1)],                              # QtdEmbalagem negativa
    [_produto(1, 9.12, 24), _produto(2, 9.12, 12)],       # par com embalagens diferentes
    [_produto(1, 9.12, 24), _produto(2, "abc", 24)],      # um código do par com preço inválido
])
def test_sem_preco_confiavel(produtos):
    assert preco_da_opcao(_opcao(*produtos)) is None


def test_produto_sem_os_campos_de_preco():
    assert preco_da_opcao(Opcao(descricao="X", numero="1", produtos=({"codigo_produto": 1},))) is None


@pytest.mark.parametrize(("quantidade", "embalagem", "texto"), [
    (2, 1, "quantidade 2"), (1, 1, "quantidade 1"),
    (2, 4, "2 conjuntos de 4 peças"), (1, 24, "1 conjunto de 24 peças"),
])
def test_descrever_quantidade(quantidade, embalagem, texto):
    assert descrever_quantidade(quantidade, embalagem) == texto


@pytest.mark.parametrize(("quantidade", "embalagem", "texto"), [
    (87, 1, "87"), (3, 4, "3 conjuntos"), (1, 4, "1 conjunto"),
])
def test_descrever_quantidade_curta(quantidade, embalagem, texto):
    """M40 e M42: a quantidade sem o rótulo "quantidade", e em conjuntos quando a embalagem é maior que 1."""
    assert descrever_quantidade(quantidade, embalagem, curta=True) == texto
