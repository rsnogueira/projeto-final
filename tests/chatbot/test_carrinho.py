"""Carrinho do pedido: quantidade, comandos de ajuste, linhas da M30, JSON e alertas por produto."""

import json
from decimal import Decimal

import pytest

from chatbot_vendas.realizar_pedido.busca_pecas import Opcao
from chatbot_vendas.realizar_pedido.carrinho import (
    Carrinho,
    ItemPedido,
    alertas_dos_produtos,
    interpretar_ajustes,
    interpretar_quantidade,
)
from chatbot_vendas.realizar_pedido.preco import PrecoVenda

EVIDENCIA_PRECO = {"tabela": "PRODUTO", "chave": {"CodigoProduto": 6809}, "coluna": "PrecoProduto",
                   "valor_original": 104.66}
EVIDENCIA_EMBALAGEM = {"tabela": "PRODUTO", "chave": {"CodigoProduto": 6809}, "coluna": "QtdEmbalagem",
                       "valor_original": 2}
CONJUNTO = PrecoVenda(valor=Decimal("104.66"), embalagem=2, codigo_produto=6809,
                      evidencias=[EVIDENCIA_PRECO, EVIDENCIA_EMBALAGEM])
UNIDADE = PrecoVenda(valor=Decimal("449.61"), embalagem=1, codigo_produto=6809,
                     evidencias=[EVIDENCIA_PRECO, EVIDENCIA_EMBALAGEM])

VEICULO = {"descricao": "NISSAN SENTRA, 2016, motor CVVTCS 2.0 16V, FLEX", "chave_motor": "CVVTCS|2.0|16V|L4|DOHC",
           "combustivel": "FLEX", "codigos_aplicacao": [34568]}


def _produto(codigo: int, numero: str) -> dict:
    return {"codigo_produto": codigo, "numero_produto": {"original": numero, "normalizado": numero,
                                                         "evidencia": {"tabela": "PRODUTO"}}}


OPCAO = Opcao(descricao="BRONZINA BIELA STD", numero="55.386.007",
              produtos=(_produto(6809, "55.386.007"), _produto(11837, "#NAC_55.386.007")))
ALERTA_PRECO = {"codigo": "PRECO_AUSENTE", "severidade": "revisao", "mensagem": "Preço ausente.",
                "evidencias": [{"tabela": "PRODUTO", "chave": {"CodigoProduto": 6809}, "coluna": "PrecoProduto",
                                "valor_original": None}],
                "contexto": {"codigos_produto": [6809]}}
ALERTA_DUPLICIDADE = {"codigo": "POSSIVEL_PRODUTO_DUPLICADO", "severidade": "revisao", "mensagem": "Duplicado.",
                      "evidencias": [{"tabela": "PRODUTO", "chave": {"CodigoProduto": c}, "coluna": "NumeroProduto",
                                      "valor_original": n} for c, n in ((6809, "55.386.007"), (11837, "#NAC_55.386.007"),
                                                                       (6810, "55.456.007"), (11838, "#NAC_55.456.007"))],
                      "contexto": {"grupos_duplicidade": [[6809, 11837], [6810, 11838]]}}
RESPOSTA = {"alertas": [ALERTA_PRECO, ALERTA_DUPLICIDADE, {"codigo": "X", "severidade": "info", "mensagem": "",
                                                           "contexto": {}}]}


def _item(quantidade: int = 2, alertas=None, preco: PrecoVenda = CONJUNTO) -> ItemPedido:
    return ItemPedido(veiculo=VEICULO, peca_solicitada="bronzina", opcao=OPCAO, quantidade=quantidade, preco=preco,
                      alertas=alertas if alertas is not None else [])


@pytest.mark.parametrize(("texto", "esperado"), [
    ("2", 2), ("2 unidades", 2), ("duas", 2), ("Quero 3 peças", 3), ("dez", 10), ("uma unidade", 1),
    ("0", 0), ("1000", 1000), ("a de biela", None), ("", None), ("2 e 3", None),
])
def test_interpretar_quantidade(texto, esperado):
    assert interpretar_quantidade(texto) == esperado


def test_interpretar_ajustes():
    assert interpretar_ajustes("tirar o 2 e item 1: 4") == [("remover", 2, None), ("alterar", 1, 4)]
    assert interpretar_ajustes("Remover item 3") == [("remover", 3, None)]
    assert interpretar_ajustes("item 2 quantidade 10") == [("alterar", 2, 10)]
    assert interpretar_ajustes("oi") is None


def test_linhas_da_m30_com_preco_e_total():
    carrinho = Carrinho()
    carrinho.adicionar(_item(2))
    carrinho.adicionar(_item(3, preco=UNIDADE))
    veiculo_peca = "NISSAN SENTRA, 2016, motor CVVTCS 2.0 16V, FLEX, BRONZINA BIELA STD (55.386.007)"
    assert carrinho.linhas() == [
        f"Item 1, {veiculo_peca}, 2 conjuntos de 2 peças, valor do conjunto R$ 104,66, total R$ 209,32",
        f"Item 2, {veiculo_peca}, quantidade 3, valor unitário R$ 449,61, total R$ 1.348,83"]
    assert carrinho.total() == Decimal("1558.15")


def test_aplicar_remove_e_altera_pela_numeracao_mostrada():
    carrinho = Carrinho()
    for quantidade in (1, 2, 3):
        carrinho.adicionar(_item(quantidade))
    assert carrinho.aplicar([("remover", 1, None), ("alterar", 3, 9)]) is True
    assert [i.quantidade for i in carrinho.itens] == [2, 9]


@pytest.mark.parametrize("ajustes", [[("alterar", 5, 1)], [("alterar", 1, 0)], [("alterar", 1, 1000)],
                                     [("remover", 0, None)], [("remover", 1, None), ("alterar", 9, 1)]])
def test_aplicar_invalido_nao_muda_nada(ajustes):
    carrinho = Carrinho()
    carrinho.adicionar(_item(2))
    assert carrinho.aplicar(ajustes) is False
    assert [i.quantidade for i in carrinho.itens] == [2]


def test_esvaziar():
    carrinho = Carrinho()
    carrinho.adicionar(_item(2))
    assert carrinho.vazio is False
    assert carrinho.aplicar([("remover", 1, None)]) is True
    assert carrinho.vazio is True


def _chaves(valor) -> set[str]:
    if isinstance(valor, dict):
        return set(valor) | {c for v in valor.values() for c in _chaves(v)}
    if isinstance(valor, list):
        return {c for v in valor for c in _chaves(v)}
    return set()


def test_para_json():
    carrinho = Carrinho()
    carrinho.adicionar(_item(2, alertas_dos_produtos(RESPOSTA, OPCAO.codigos_produto)))
    dados = carrinho.para_json("21112026_chat_1.txt", 1, "2026-11-21T10:00:00")
    assert (dados["sessao"], dados["pedido"], dados["status"]) == ("21112026_chat_1.txt", 1, "confirmado")
    item = dados["itens"][0]
    assert item["item"] == 1 and item["quantidade"] == 2 and item["origem_quantidade"] == "usuário"
    assert item["peca"]["codigos_produto"] == [6809, 11837]
    assert item["peca"]["produtos"][1]["numero_produto"]["evidencia"] == {"tabela": "PRODUTO"}
    assert item["veiculo"]["chave_motor"] == "CVVTCS|2.0|16V|L4|DOHC"
    assert item["revisao_humana"] is True
    assert not {"nome", "telefone"} & _chaves(dados)
    assert "usuário" in json.dumps(dados, ensure_ascii=False)
    assert item["preco"] == {
        "moeda": "BRL", "unidade_venda": "conjunto", "pecas_por_unidade_venda": 2,
        "valor_unidade_venda": "104.66", "total_item": "209.32", "codigo_produto": 6809,
        "evidencias": [EVIDENCIA_PRECO, EVIDENCIA_EMBALAGEM],
    }
    assert (dados["moeda"], dados["total_pedido"]) == ("BRL", "209.32")
    assert not any("Sem preço" in o for o in dados["observacoes"])


def test_json_totais_recalculados_batem_com_os_itens():
    """Validação do CLAUDE.md: o total de cada item é valor × quantidade, e o do pedido é a soma dos itens."""
    carrinho = Carrinho()
    carrinho.adicionar(_item(2))
    carrinho.adicionar(_item(3, preco=UNIDADE))
    dados = json.loads(json.dumps(carrinho.para_json("s.txt", 1, "x"), ensure_ascii=False))
    soma = Decimal("0")
    for item in dados["itens"]:
        total = Decimal(item["preco"]["valor_unidade_venda"]) * item["quantidade"]
        assert Decimal(item["preco"]["total_item"]) == total
        soma += total
    assert Decimal(dados["total_pedido"]) == soma == Decimal("1558.15")
    assert dados["itens"][1]["preco"]["unidade_venda"] == "unidade"


def test_alertas_dos_produtos():
    alertas = alertas_dos_produtos(RESPOSTA, [11837])
    assert [(a["codigo"], a["codigos_produto"]) for a in alertas] == [("POSSIVEL_PRODUTO_DUPLICADO", [6809, 11837])]
    assert [e["chave"]["CodigoProduto"] for e in alertas[0]["evidencias"]] == [6809, 11837]
    assert [a["codigo"] for a in alertas_dos_produtos(RESPOSTA, [6809, 11837])] == ["PRECO_AUSENTE",
                                                                                      "POSSIVEL_PRODUTO_DUPLICADO"]


@pytest.mark.parametrize("texto", ["tirar 2 unidades do item 1", "remover 1 unidade do item 2", "tira 3 peças do 1",
                                   "item 1 com 2 a mais", "item 1: -4"])
def test_ajustes_ambiguos_nao_viram_comando(texto):
    """Revisão final, achados 2 e 3: quantidade a tirar ou com sinal não remove nem altera item."""
    assert interpretar_ajustes(texto) is None


def test_quantidade_com_sinal():
    assert interpretar_quantidade("-5") == -5
    assert interpretar_quantidade("+3") == 3


def test_revisao_humana_pelo_alerta_do_veiculo():
    """Revisão final, achado 7: combustível conflitante (alerta do veículo) exige revisão mesmo sem alerta da peça."""
    carrinho = Carrinho()
    veiculo = {**VEICULO, "alertas": [{"codigo": "COMBUSTIVEL_CONFLITANTE", "severidade": "revisao"}]}
    carrinho.adicionar(ItemPedido(veiculo=veiculo, peca_solicitada="bronzina", opcao=OPCAO, quantidade=1,
                                  preco=CONJUNTO, alertas=[]))
    assert carrinho.para_json("s.txt", 1, "x")["itens"][0]["revisao_humana"] is True
