"""Catálogo de mensagens do chatbot: igual ao da skill e montagem dos textos variáveis."""

from pathlib import Path

from chatbot_vendas import mensagens
from chatbot_vendas.mensagens import MENSAGENS, dados_do_veiculo, descrever_faltantes, formatar, juntar, lista_numerada

REFERENCIA = (Path(__file__).resolve().parents[2] / ".claude" / "skills" / "analise-pedido-orcamento"
              / "references" / "fluxo-e-mensagens.md")


def test_catalogo_igual_ao_da_skill():
    assert list(MENSAGENS) == [f"M{i}" for i in range(1, 26)]
    texto = REFERENCIA.read_text(encoding="utf-8")
    ausentes = {codigo: msg for codigo, msg in MENSAGENS.items() if msg not in texto}
    assert not ausentes, f"mensagens do chatbot que não estão na skill: {ausentes}"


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
