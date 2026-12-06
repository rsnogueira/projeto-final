"""Busca e seleção de peças (fase realizar_pedido): palavras, pares #NAC_, regra de tipo/detalhe/exato e refino."""

import pytest

from chatbot_vendas.api import ClienteApi
from chatbot_vendas.realizar_pedido.busca_pecas import Opcao, agrupar_pares, palavras, refinar, selecionar


def _valor(texto: str) -> dict:
    return {"original": texto, "normalizado": texto}


def produto(codigo: int, grupo: str, descricao: str, numero: str) -> dict:
    return {"codigo_produto": codigo, "grupo": _valor(grupo), "descricao": _valor(descricao),
            "numero_produto": _valor(numero)}


LIVINA_SINTETICO = [
    produto(1, "GUIAS DE VALVULA", "GUIA DE VALVULA ADM TIIDA 1.8 16V STD", "11.2594.007"),
    produto(2, "VALVULAS PARA MOTOR", "VALVULA ADM NISSAN TIDA 18 16V", "54.484.0071"),
    produto(3, "VALVULAS PARA MOTOR", "VALVULA ESC NISSAN TIDA 18 16V", "54.485.0071"),
    produto(4, "EIXOS DE COMANDO", "EIXO DE COMANDO ADM NISSAN FRONTIER 2.5L 16V", "52.119.0071"),
]


def _numeros(selecao) -> list[str]:
    return [o.numero for o in selecao.opcoes]


# --- palavras e pares ---------------------------------------------------------------------------------------------

def test_palavras_normaliza_singulariza_e_tira_vazias():
    assert palavras("Bronzinas de biela +0,25") == ["BRONZINA", "BIELA", "0,25"]
    assert palavras("jogo de anéis 0.50") == ["ANEL", "0,50"]
    assert palavras("VALVULAS PARA MOTOR") == ["VALVULA", "MOTOR"]


def test_par_nac_vira_uma_opcao_com_os_dois_produtos():
    par = [produto(6809, "BRONZINA", "BRONZINA BIELA STD", "55.386.007"),
           produto(11837, "BRONZINA", "BRONZINA BIELA STD", "#NAC_55.386.007"),
           produto(6810, "BRONZINA", "BRONZINA MANCAL STD", "55.456.007")]
    opcoes = agrupar_pares(par)
    assert [(o.numero, [p["codigo_produto"] for p in o.produtos]) for o in opcoes] == [
        ("55.386.007", [6809, 11837]), ("55.456.007", [6810])]
    assert opcoes[0].texto() == "BRONZINA BIELA STD (55.386.007)"


def test_nac_sem_par_mantem_o_proprio_numero():
    assert agrupar_pares([produto(9, "BRONZINA", "BRONZINA X", "#NAC_55.1")])[0].numero == "#NAC_55.1"


# --- regra de seleção ---------------------------------------------------------------------------------------------

def test_valvula_fica_com_as_valvulas_e_exata():
    selecao = selecionar("válvula", LIVINA_SINTETICO)
    assert _numeros(selecao) == ["54.484.0071", "54.485.0071"]
    assert selecao.exato is True


def test_guia_de_valvula_fica_com_as_guias():
    selecao = selecionar("guia de válvula", LIVINA_SINTETICO)
    assert _numeros(selecao) == ["11.2594.007"]
    assert selecao.exato is True


def test_cabeca_do_pedido_manda_comando_de_valvulas_fica_com_o_eixo():
    selecao = selecionar("comando de válvulas", LIVINA_SINTETICO)
    assert _numeros(selecao) == ["52.119.0071"]
    assert selecao.exato is False  # o tipo casa por uma palavra do grupo, não pela cabeça


def test_tipo_que_nao_casa_fica_fora():
    assert selecionar("pneu", LIVINA_SINTETICO).opcoes == []
    assert selecionar("", LIVINA_SINTETICO).opcoes == []


def test_detalhe_que_nao_casa_vira_aproximado():
    selecao = selecionar("válvula de escape std", LIVINA_SINTETICO)
    assert _numeros(selecao) == ["54.484.0071", "54.485.0071"]  # ESCAPE e STD não casam: empate no detalhe
    assert selecao.exato is False


def test_refinar_escolhe_pelas_palavras_da_resposta():
    opcoes = agrupar_pares(LIVINA_SINTETICO[1:3])
    assert [o.numero for o in refinar("a de esc", opcoes)] == ["54.485.0071"]
    assert refinar("qualquer", opcoes) == []
    assert len(refinar("nissan", opcoes)) == 2


# --- base real ----------------------------------------------------------------------------------------------------

SENTRA = [34568, 34569, 34570]
FRONTIER_SPRINT = [13760, 13761, 13762, 13763, 13764]
FRONTIER_YD25ETI = [13823, 13824, 13979, 35368, 35369]
LIVINA = [15568]
KICKS = [15365, 15366, 15368, 15369, 15370, 15372, 15373, 31383, 31483, 32111, 34585, 34586]


@pytest.fixture
def pecas_de(transporte_api):
    return lambda codigos: ClienteApi(transporte_api).pecas(codigos)["dados"]


@pytest.mark.base_real
@pytest.mark.parametrize(("codigos", "peca", "numeros", "exato"), [
    # só peças com preço chegam (regra de 2026-12-06): nenhuma bronzina nem anel de pistão do Livina
    (SENTRA, "bronzina", [], False),
    (FRONTIER_YD25ETI, "bronzina de biela", [], False),
    (LIVINA, "bronzina", [], False),
    (LIVINA, "pistão", [], False),
    (FRONTIER_SPRINT, "camisas", ["61.151.080", "61.151.280", "61.151.480", "61.151.680"], True),
    (FRONTIER_SPRINT, "guias", ["11.785.980", "11.785.180", "11.785.280", "11.785.380", "11.785.580", "11.785.080"], True),
    (FRONTIER_SPRINT, "válvula de escape", ["54.217.0801", "54.218.0801"], False),
    (LIVINA, "válvula", ["54.484.0071", "54.485.0071"], True),
    (LIVINA, "válvula adm std", ["54.484.0071"], False),
    (LIVINA, "guia de válvula", ["11.2594.207", "11.2594.007", "11.2595.207", "11.2595.007"], True),
    (LIVINA, "guia de válvula esc std", ["11.2595.007"], True),
    (KICKS, "válvula", ["11.2501.907", "11.2501.007"], False),
])
def test_selecao_na_base_real(pecas_de, codigos, peca, numeros, exato):
    selecao = selecionar(peca, pecas_de(codigos))
    assert _numeros(selecao) == numeros
    assert selecao.exato is (exato if numeros else False)
    # os #NAC_ não têm preço e não chegam: cada opção é um produto só
    assert all(isinstance(o, Opcao) and len(o.produtos) == 1 for o in selecao.opcoes)


def test_refinar_exige_que_todas_as_palavras_estejam_nas_opcoes():
    """Revisão final, achado 1: "e o anel 0,50?" na lista de bronzinas é pedido novo, não refino."""
    opcoes = agrupar_pares([produto(1, "BRONZINA", "BRONZINA BIELA STD", "55.1"),
                            produto(2, "BRONZINA", "BRONZINA MANCAL +0,50", "55.2")])
    assert refinar("e o anel 0,50", opcoes) == []
    assert refinar("vocês atendem o Versa?", opcoes) == []
    assert [o.numero for o in refinar("mancal 0,50", opcoes)] == ["55.2"]


# --- quantidade disponível da opção (QtdProduto) -----------------------------------------------------------------

def _com_quantidade(codigo: int, numero: str, quantidade) -> dict:
    item = produto(codigo, "VALVULAS PARA MOTOR", "VALVULA ESC NISSAN TIDA 18 16V", numero)
    item["quantidade_disponivel"] = {"original": quantidade, "normalizado": quantidade}
    return item


def test_disponivel_do_par_e_o_maior_dos_codigos():
    [opcao] = agrupar_pares([_com_quantidade(5330, "54.485.0071", 87), _com_quantidade(9999, "#NAC_54.485.0071", 0)])
    assert (opcao.disponivel(), opcao.codigo_estoque(), opcao.estoque_ausente()) == (87, 5330, False)


def test_disponivel_ausente_ou_negativo_conta_zero():
    [sem_campo] = agrupar_pares([produto(1, "VALVULAS PARA MOTOR", "VALVULA X", "1.1")])
    assert (sem_campo.disponivel(), sem_campo.estoque_ausente()) == (0, True)
    [negativo] = agrupar_pares([_com_quantidade(2, "2.2", -3)])
    assert (negativo.disponivel(), negativo.estoque_ausente()) == (0, False)
