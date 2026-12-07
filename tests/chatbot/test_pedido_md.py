"""Pedido em Markdown para os vendedores: o mesmo conteúdo do JSON, com nome e telefone (exceção do usuário, 2026-12-07)."""

from decimal import Decimal

from chatbot_vendas.realizar_pedido.busca_pecas import Opcao
from chatbot_vendas.realizar_pedido.carrinho import Carrinho, ItemPedido
from chatbot_vendas.realizar_pedido.pedido_md import formatar_telefone, pedido_em_markdown
from chatbot_vendas.realizar_pedido.preco import PrecoVenda

FRONTIER = {"descricao": "NISSAN FRONTIER, 2004, motor 4.07 TCA SPRINT 2.8 12V L4 SOHC, DIESEL", "fabricante": "NISSAN",
            "modelo": "FRONTIER", "ano": "2004", "motorizacao": "4.07 TCA SPRINT 2.8 12V L4 SOHC",
            "combustivel": "DIESEL", "alertas": []}


def _item(descricao: str, numero: str, quantidade: int, valor: str, embalagem: int, veiculo=None,
          alertas=None) -> ItemPedido:
    return ItemPedido(veiculo=veiculo or FRONTIER, peca_solicitada="peça",
                      opcao=Opcao(descricao=descricao, numero=numero, produtos=({"codigo_produto": 1},)),
                      quantidade=quantidade, preco=PrecoVenda(valor=Decimal(valor), embalagem=embalagem,
                                                              codigo_produto=1, evidencias=[]),
                      alertas=alertas or [])


def _dados(*itens: ItemPedido) -> dict:
    carrinho = Carrinho()
    for item in itens:
        carrinho.adicionar(item)
    return carrinho.para_json("06122026_chat_1.txt", 1, "2026-12-06T20:14:20")


EXEMPLO_DO_USUARIO = (
    "## Pedido feito em 06/12/2026, às 20:14:20\n"
    "\n"
    "### Cliente\n"
    " Nome: Gustavo Santos   \n"
    " Telefone: 21 985093467   \n"
    "\n"
    "### Itens do Pedido\n"
    "1. Veículo: **NISSAN FRONTIER, 2004**   \n"
    "   motor: 4.07 TCA SPRINT 2.8 12V L4 SOHC, DIESEL   \n"
    '   Item: ==CAMISAS DE CILINDRO MWM SPRINT C/ PARACHAMA+0.060"== (61.151.680)   \n'
    "   Quantidade: 2 conjuntos de 2 peças   \n"
    "   Valor do conjunto: R$ 109,89   \n"
    "   Total: R$ 219,78   \n"
    "2. Veículo: **NISSAN FRONTIER, 2004**   \n"
    "   motor: 4.07 TCA SPRINT 2.8 12V L4 SOHC, DIESEL   \n"
    "   Item: ==GUIA DE VALVULA MWM SPRINT 4.07/6.07 +0,50== (11.785.580)   \n"
    "   Quantidade: 1 conjunto de 24 peças   \n"
    "   Valor do conjunto: R$ 9,57   \n"
    "   Total: R$ 9,57   \n"
    "\n"
    "### Total do pedido: R$ 229,35\n"
)


def test_reproduz_o_exemplo_do_usuario():
    dados = _dados(_item('CAMISAS DE CILINDRO MWM SPRINT C/ PARACHAMA+0.060"', "61.151.680", 2, "109.89", 2),
                   _item("GUIA DE VALVULA MWM SPRINT 4.07/6.07 +0,50", "11.785.580", 1, "9.57", 24))
    assert pedido_em_markdown(dados, "Gustavo Santos", "21985093467") == EXEMPLO_DO_USUARIO


def test_item_vendido_por_unidade():
    texto = pedido_em_markdown(_dados(_item("EIXO DE COMANDO", "52.029.0311", 3, "449.61", 1)), "Ana", "1133334444")
    assert "   Quantidade: 3   \n   Valor unitário: R$ 449,61   \n   Total: R$ 1.348,83   \n" in texto
    assert texto.endswith("### Total do pedido: R$ 1.348,83\n")


def test_linha_de_revisao_quando_o_item_exige():
    veiculo = {**FRONTIER, "alertas": [{"codigo": "COMBUSTIVEL_CONFLITANTE", "severidade": "revisao",
                                        "mensagem": "O mesmo motor aparece com combustíveis diferentes."}]}
    alerta_peca = {"codigo": "POSSIVEL_PRODUTO_DUPLICADO", "severidade": "revisao", "mensagem": "Possível duplicado.",
                   "codigos_produto": [1], "evidencias": []}
    informativo = {"codigo": "X", "severidade": "info", "mensagem": "Só informativo."}
    texto = pedido_em_markdown(_dados(_item("GUIA", "11.785.580", 1, "9.57", 24, veiculo=veiculo,
                                            alertas=[alerta_peca, informativo]),
                                      _item("CAMISA", "61.151.680", 1, "109.89", 2)), "Ana", "1133334444")
    revisao = ("   Revisão: O mesmo motor aparece com combustíveis diferentes. (COMBUSTIVEL_CONFLITANTE); "
               "Possível duplicado. (POSSIVEL_PRODUTO_DUPLICADO)   \n")
    assert texto.count("Revisão:") == 1  # o item 2 não exige revisão
    assert "   Total: R$ 9,57   \n" + revisao + "2. Veículo:" in texto
    assert "Só informativo." not in texto


def test_veiculo_sem_fabricante_motor_ou_combustivel():
    veiculo = {**FRONTIER, "fabricante": None, "combustivel": None}
    texto = pedido_em_markdown(_dados(_item("GUIA", "1", 1, "9.57", 24, veiculo=veiculo)), "Ana", "1133334444")
    assert "1. Veículo: **FRONTIER, 2004**   \n   motor: 4.07 TCA SPRINT 2.8 12V L4 SOHC   \n" in texto
    sem_motor = {**veiculo, "motorizacao": None}
    texto = pedido_em_markdown(_dados(_item("GUIA", "1", 1, "9.57", 24, veiculo=sem_motor)), "Ana", "1133334444")
    assert "motor:" not in texto


def test_dez_itens_mantem_o_alinhamento():
    texto = pedido_em_markdown(_dados(*(_item("GUIA", str(n), 1, "1.00", 1) for n in range(10))), "Ana", "1133334444")
    assert "10. Veículo: **NISSAN FRONTIER, 2004**   \n    motor:" in texto


def test_nome_ou_telefone_ausente():
    texto = pedido_em_markdown(_dados(_item("GUIA", "1", 1, "1.00", 1)), None, None)
    assert " Nome: (não informado)   \n Telefone: (não informado)   \n" in texto


def test_formatar_telefone():
    assert formatar_telefone("21985093467") == "21 985093467"
    assert formatar_telefone("1133334444") == "11 33334444"
    assert formatar_telefone("123") == "123"  # fora do formato validado: como está
