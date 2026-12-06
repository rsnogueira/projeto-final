"""Validação da quantidade disponível (PRODUTO.QtdProduto) no pedido, sobre a base real (API em processo, LLM simulada).

Livina 2013: válvula ADM (54.484.0071) com 196 e ESC (54.485.0071) com 87; a guia ADM +0,20 (11.2594.207) com 0.
Sentra 2016: todas as bronzinas com 0.
"""

import json

import pytest
from apoio_chatbot import em_conjuntos, interp, m27, m39, opcao, veic
from apoio_chatbot import m30 as m30_itens

from chatbot_vendas.interpretacao import PecaPedida
from chatbot_vendas.mensagens import MENSAGENS as M

pytestmark = pytest.mark.base_real

LIVINA = "válvula do Livina 2013"
ROTEIRO = {LIVINA: interp(veiculos=[veic("Livina", "2013", pecas=["válvula"])]), "oi": interp("saudacao")}
M10_LIVINA = "Veículo encontrado com sucesso: NISSAN LIVINA, 2013, motor MR18DE 1.8 16V L4 DOHC, FLEX."
VEICULO_LIVINA = "NISSAN LIVINA, 2013, motor MR18DE 1.8 16V L4 DOHC, FLEX"
ADM = "VALVULA ADM NISSAN TIDA 18 16V (54.484.0071)"  # conjunto de 8
ESC = "VALVULA ESC NISSAN TIDA 18 16V (54.485.0071)"  # conjunto de 8; 87 conjuntos em estoque
M26_VALVULAS = "\n".join(["Encontrei estas opções de válvula para o seu veículo. Qual delas você deseja?",
                          f"1. {opcao(ADM)}", f"2. {opcao(ESC)}"])
M28 = M["M28"]


def m40(disponivel: int, peca: str) -> str:
    return f"Temos {em_conjuntos(disponivel, peca)} de {peca} em estoque. Deseja essa quantidade?"


def m41(peca: str) -> str:
    return f"Não temos {peca} em estoque. A peça não entrou no pedido."


def m42(quantidade: int, peca: str, anterior: int) -> str:
    return (f"Não temos estoque para {em_conjuntos(quantidade, peca)} de {peca}. "
            f"O item 1 continua com {em_conjuntos(anterior, peca)}.")


def m30(*itens: tuple[str, int]) -> str:
    return m30_itens(*((VEICULO_LIVINA, peca, q) for peca, q in itens))


def _pendencias(conversa) -> list[str]:
    return conversa.encerrar().read_text(encoding="utf-8-sig").split("=== Pendências da sessão ===\n", 1)[1].splitlines()


def _livina_esc(nova_conversa, roteiro=None):
    conversa = nova_conversa({**ROTEIRO, **(roteiro or {})})
    assert conversa.responder(LIVINA) == [M10_LIVINA, M26_VALVULAS]
    assert conversa.responder("2") == [m27(ESC)]
    return conversa


def test_quantidade_dentro_do_disponivel(nova_conversa):
    conversa = _livina_esc(nova_conversa)
    assert conversa.responder("2") == [m39(ESC, 2), M28]


def test_acima_do_disponivel_oferece_e_o_cliente_aceita(nova_conversa):
    conversa = _livina_esc(nova_conversa)
    assert conversa.responder("100") == [m40(87, ESC)]
    assert conversa.responder("sim") == [m39(ESC, 87), M28]
    assert any("pedida 100, disponível 87; o cliente aceitou" in p for p in _pendencias(conversa))


def test_acima_do_disponivel_e_o_cliente_recusa(nova_conversa):
    conversa = _livina_esc(nova_conversa)
    conversa.responder("100")
    assert conversa.responder("não") == ["A peça válvula não entrou no pedido.", M28]
    assert any("pedida 100, disponível 87; o cliente recusou" in p for p in _pendencias(conversa))


def test_quantidade_do_pedido_acima_do_disponivel(nova_conversa):
    texto = "200 válvulas do Livina 2013"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Livina", "2013",
                                                           pecas=[PecaPedida(nome="válvulas", quantidade="200")])])})
    assert conversa.responder(texto)[0] == M10_LIVINA
    assert conversa.responder("2") == [m40(87, ESC)]


def test_mesma_opcao_duas_vezes_desconta_o_carrinho(nova_conversa):
    conversa = _livina_esc(nova_conversa, {"e a válvula?": interp(pecas_gerais=["válvula"])})
    assert conversa.responder("80") == [m39(ESC, 80), M28]
    assert conversa.responder("e a válvula?") == [M26_VALVULAS]
    assert conversa.responder("2") == [m27(ESC)]
    assert conversa.responder("10") == [m40(7, ESC)]


def test_tres_invalidas_na_oferta(nova_conversa):
    conversa = _livina_esc(nova_conversa)
    conversa.responder("100")
    assert conversa.responder("oi") == [m40(87, ESC)]
    assert conversa.responder("oi") == [m40(87, ESC)]
    assert conversa.responder("oi") == ["A peça válvula não entrou no pedido.", M28]


def test_ajuste_acima_do_disponivel(nova_conversa):
    conversa = _livina_esc(nova_conversa)
    conversa.responder("2")
    assert conversa.responder("não") == [m30((ESC, 2))]
    assert conversa.responder("não") == [M["M32"]]
    assert conversa.responder("item 1: 100") == [m42(100, ESC, 2), m30((ESC, 2))]
    assert conversa.responder("item 1: 87") == [m30((ESC, 87))]


def test_opcao_sem_estoque_marcada_e_escolhida(nova_conversa):
    texto = "guia de válvula do Livina 2013"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Livina", "2013", pecas=["guia de válvula"])])})
    guia_zerada = "GUIA DE VALVULA ADM TIIDA 1.8 16V +0,20 (11.2594.207)"
    assert conversa.responder(texto)[1] == "\n".join([
        "Encontrei estas opções de guia de válvula para o seu veículo. Qual delas você deseja?",
        f"1. {opcao(guia_zerada, sem_estoque=True)}", f"2. {opcao('GUIA DE VALVULA ADM TIIDA 1.8 16V STD (11.2594.007)')}",
        f"3. {opcao('GUIA DE VALVULA ESC TIIDA 1.8 16V +0,20 (11.2595.207)')}",
        f"4. {opcao('GUIA DE VALVULA ESC TIIDA 1.8 16V STD (11.2595.007)')}"])
    assert conversa.responder("1") == [m41(guia_zerada), M28]
    assert "[INFORMATIVA] guia de válvula: sem estoque (11.2594.207); não entrou no pedido" in _pendencias(conversa)


def test_escolha_direta_sem_estoque(nova_conversa):
    texto = "guia de válvula adm 0,20 do Livina 2013"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Livina", "2013", pecas=["guia de válvula adm 0,20"])])})
    assert conversa.responder(texto) == [M10_LIVINA, m41("GUIA DE VALVULA ADM TIIDA 1.8 16V +0,20 (11.2594.207)"), M28]


def test_bronzina_sem_preco_vira_m29_e_as_ocultadas_vao_para_o_txt(nova_conversa, transporte_api):
    """Regra de 2026-12-06: peça sem preço não aparece na busca; o alerta da API vira [INFORMATIVA] no TXT."""
    texto = "bronzina do Sentra 2016"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Sentra", "2016", pecas=["bronzina"])])})
    veiculo = "NISSAN SENTRA, 2016, motor CVVTCS 2.0 L 16V DOHC L4, FLEX"
    assert conversa.responder(texto)[1:] == [f"Não encontramos bronzina para {veiculo}.", M28]
    [alerta] = [a for r in transporte_api.respostas for a in r.get("alertas") or []
                if a["codigo"] == "PRODUTOS_SEM_PRECO_OCULTOS"]
    codigos = ", ".join(str(c) for c in sorted(alerta["contexto"]["codigos_produto"]))
    assert len(alerta["contexto"]["codigos_produto"]) == 10
    assert f"[INFORMATIVA] 10 peças sem preço ocultadas para {veiculo}: {codigos}" in _pendencias(conversa)


def test_json_traz_o_estoque_com_evidencia(nova_conversa, tmp_path):
    conversa = _livina_esc(nova_conversa)
    for resposta in ("2", "não", "sim"):
        conversa.responder(resposta)
    item = json.loads((tmp_path / "chat" / "21112026_chat_1_pedido_1.json").read_text(encoding="utf-8"))["itens"][0]
    assert item["estoque"]["codigo_produto"] == 5330
    assert item["estoque"]["quantidade_disponivel"]["evidencia"] == {
        "tabela": "PRODUTO", "chave": {"CodigoProduto": 5330}, "coluna": "QtdProduto", "valor_original": 87}


# --- revisão final do branch: reproduções ------------------------------------------------------------------------

def _duas_linhas_esc(nova_conversa, primeira: int, segunda: int):
    """Duas linhas da mesma válvula ESC (disponível 87) no pedido, já na validação (M30)."""
    conversa = _livina_esc(nova_conversa, {"e a válvula?": interp(pecas_gerais=["válvula"])})
    conversa.responder(str(primeira))
    conversa.responder("e a válvula?")
    conversa.responder("2")
    assert conversa.responder(str(segunda)) == [m39(ESC, segunda), M28]
    assert conversa.responder("não") == [m30((ESC, primeira), (ESC, segunda))]
    return conversa


def test_ajuste_confere_o_pedido_como_vai_ficar(nova_conversa):
    conversa = _duas_linhas_esc(nova_conversa, 2, 2)
    assert conversa.responder("item 1: 80 e item 2: 80") == [m42(80, ESC, 2), m30((ESC, 2), (ESC, 2))]


def test_ajuste_que_tira_um_item_libera_o_estoque_para_outro(nova_conversa):
    conversa = _duas_linhas_esc(nova_conversa, 80, 5)
    assert conversa.responder("tirar o 1 e item 2: 85") == [m30((ESC, 85))]


def test_ajuste_invalido_nao_vira_m42(nova_conversa):
    conversa = _duas_linhas_esc(nova_conversa, 2, 2)
    assert conversa.responder("item 1: 1000") == [m30((ESC, 2), (ESC, 2))]


@pytest.mark.parametrize(("resposta", "quantidade"), [("50", 50), ("sim, 87", 87), ("quero 40 unidades", 40)])
def test_m40_aceita_uma_quantidade_ate_o_disponivel(nova_conversa, resposta, quantidade):
    conversa = _livina_esc(nova_conversa)
    conversa.responder("100")
    assert conversa.responder(resposta) == [m39(ESC, quantidade), M28]


def test_m40_com_quantidade_acima_do_disponivel_repete(nova_conversa):
    conversa = _livina_esc(nova_conversa)
    conversa.responder("100")
    assert conversa.responder("90") == [m40(87, ESC)]


def test_json_nao_diz_que_o_estoque_nao_foi_conferido(nova_conversa, tmp_path):
    conversa = _livina_esc(nova_conversa)
    for resposta in ("2", "não", "sim"):
        conversa.responder(resposta)
    observacoes = json.loads((tmp_path / "chat" / "21112026_chat_1_pedido_1.json").read_text(encoding="utf-8"))[
        "observacoes"]
    assert not any("Estoque não conferido" in o for o in observacoes)
    assert any("PRODUTO.QtdProduto" in o for o in observacoes)
