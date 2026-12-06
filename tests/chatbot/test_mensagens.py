"""Catálogo de mensagens do chatbot: igual ao da skill e montagem dos textos variáveis."""

from pathlib import Path

from chatbot_vendas import mensagens
from chatbot_vendas.mensagens import MENSAGENS, dados_do_veiculo, descrever_faltantes, formatar, juntar, lista_numerada

REFERENCIA = (Path(__file__).resolve().parents[2] / ".claude" / "skills" / "analise-pedido-orcamento"
              / "references" / "fluxo-e-mensagens.md")


def test_catalogo_igual_ao_da_skill():
    assert list(MENSAGENS) == [f"M{i}" for i in range(1, 46)]
    texto = REFERENCIA.read_text(encoding="utf-8")
    # mensagem de várias linhas (M30): cada linha está na skill (a tabela não comporta quebra de linha)
    ausentes = {codigo: msg for codigo, msg in MENSAGENS.items()
                if not all(parte in texto for parte in msg.split("\n"))}
    assert not ausentes, f"mensagens do chatbot que não estão na skill: {ausentes}"


def test_formatar_mensagens_do_estoque():
    assert formatar("M40", disponivel="87", peca_escolhida="X") == "Temos 87 de X em estoque. Deseja essa quantidade?"
    assert formatar("M41", peca_escolhida="X") == "Não temos X em estoque. A peça não entrou no pedido."
    assert formatar("M42", quantidade="100", peca_escolhida="X", n="1", quantidade_anterior="2") == (
        "Não temos estoque para 100 de X. O item 1 continua com 2.")
    assert mensagens.SEM_ESTOQUE == " — sem estoque"


def test_formatar_mensagens_do_pedido():
    assert formatar("M27", peca_escolhida="EIXO X (52.0)", preco="R$ 449,61") == (
        "Qual a quantidade de EIXO X (52.0)? Preço unitário: R$ 449,61.")
    assert formatar("M45", peca_escolhida="GUIA Y (11.7)", pecas_por_conjunto="24", preco="R$ 9,12") == (
        "Quantos conjuntos de GUIA Y (11.7) você deseja? Cada conjunto tem 24 peças e custa R$ 9,12.")
    assert formatar("M29", peca="bronzina", dados_do_veiculo="NISSAN LIVINA, 2013") == (
        "Não encontramos bronzina para NISSAN LIVINA, 2013.")
    assert formatar("M39", peca_escolhida="GUIA Y (11.7)", quantidade_do_item="2 conjuntos de 24 peças",
                    preco="R$ 9,12 o conjunto", total="R$ 18,24") == (
        "Incluído no pedido: GUIA Y (11.7), 2 conjuntos de 24 peças, R$ 9,12 o conjunto, total R$ 18,24.")
    assert formatar("M30", itens="Item 1, V, P, quantidade 2", total="R$ 10,00") == (
        "Confira o seu pedido:\nItem 1, V, P, quantidade 2\nTotal do pedido: R$ 10,00\nConfirma o pedido?")
    assert formatar("M44", peca_escolhida="X") == "Não temos o preço de X confirmado. A peça não entrou no pedido."
    assert mensagens.ITEM_PEDIDO.format(n=1, veiculo="V", peca="P", quantidade="quantidade 2",
                                        preco="valor unitário R$ 5,00", total="R$ 10,00") == (
        "Item 1, V, P, quantidade 2, valor unitário R$ 5,00, total R$ 10,00")
    assert mensagens.SEPARADOR_LISTA == " — "
    assert mensagens.SEM_PRECO == " — preço indisponível"


def test_formatar_m7():
    assert formatar("M7", dados_do_veiculo="RURAL WILLYS, 2000") == (
        "Não encontramos este veículo na base RURAL WILLYS, 2000; certifique-se de que os dados estão corretos.")


def test_formatar_m11_m14_m16():
    assert formatar("M11", peca="válvulas") == (
        "A consulta da peça válvulas ainda não está disponível nesta versão. Posso ajudar em algo mais?")
    assert formatar("M14", fabricante="NISSAN") == "Sim, atendemos veículos NISSAN."
    assert formatar("M16", modelo="MARCH") == "Sim, o modelo MARCH consta na nossa base."


def test_formatar_sem_placeholder_devolve_o_texto():
    assert formatar("M4") == "Desculpe, não compreendi. Poderia reformular a pergunta?"


def test_juntar():
    assert juntar(["a"]) == "a"
    assert juntar(["a", "b"]) == "a e b"
    assert juntar(["a", "b", "c"]) == "a, b e c"


def test_descrever_faltantes():
    assert descrever_faltantes(["modelo", "ano"]) == "o modelo do veículo e o ano de fabricação"
    assert descrever_faltantes(["peca", "modelo", "ano"]) == (
        "o modelo do veículo, o ano de fabricação e a peça desejada")
    assert descrever_faltantes(["telefone"]) == "o seu telefone"


def test_dados_do_veiculo():
    assert dados_do_veiculo("MARCH", 2015, "NISSAN", "HR10 1.0 12V L3 DOHC", "FLEX") == (
        "NISSAN MARCH, 2015, motor HR10 1.0 12V L3 DOHC, FLEX")
    assert dados_do_veiculo("SENTRA", 2016, motorizacao="1.8") == "SENTRA, 2016, motor 1.8"
    assert dados_do_veiculo("RURAL WILLYS", 2000) == "RURAL WILLYS, 2000"


def test_lista_numerada():
    assert lista_numerada(mensagens.MENSAGENS["M9"], ["FLEX", "GASOLINA"]) == (
        "O combustível do seu veículo é um destes da lista?\n1. FLEX\n2. GASOLINA")
