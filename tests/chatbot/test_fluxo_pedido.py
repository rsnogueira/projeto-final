"""Fase realizar_pedido na conversa, sobre a base real (API em processo, LLM simulada).

Só peças com preço aparecem na busca por veículo (regra de 2026-12-06), então os cenários usam peças com preço e
estoque reais: válvulas e guias do Livina 2013, camisas e guias do Frontier 2008 (motor Sprint), guias do Kicks 2018 e
válvulas do March. Bronzina (sem preço em toda a base) é o caso de peça não encontrada (M29).
"""

import copy
import json

import pytest
from apoio_chatbot import conferir_revisao_no_txt, interp, linha_item, m27, m30, m39, opcao, perg, veic

from chatbot_vendas.erros import FalhaTecnica
from chatbot_vendas.interpretacao import PecaPedida
from chatbot_vendas.mensagens import MENSAGENS as M

pytestmark = pytest.mark.base_real

PEDIDO = "válvula do Livina 2013"
ROTEIRO = {PEDIDO: interp(veiculos=[veic("Livina", "2013", pecas=["válvula"])])}
M10_LIVINA = "Veículo encontrado com sucesso: NISSAN LIVINA, 2013, motor MR18DE 1.8 16V L4 DOHC, FLEX."
VEICULO_LIVINA = "NISSAN LIVINA, 2013, motor MR18DE 1.8 16V L4 DOHC, FLEX"
ADM = "VALVULA ADM NISSAN TIDA 18 16V (54.484.0071)"  # 196 em estoque
ESC = "VALVULA ESC NISSAN TIDA 18 16V (54.485.0071)"  # 87 em estoque
GUIA_ADM_STD = "GUIA DE VALVULA ADM TIIDA 1.8 16V STD (11.2594.007)"
GUIA_ESC_STD = "GUIA DE VALVULA ESC TIIDA 1.8 16V STD (11.2595.007)"
M28 = M["M28"]


def lista(cabecalho: str, itens: list[str]) -> str:
    return "\n".join([cabecalho, *(f"{i}. {item}" for i, item in enumerate(itens, start=1))])


def m26(peca: str, itens: list[str]) -> str:
    """Lista M26; cada item é a peça escolhida "{descrição} ({número})", e o preço entra pela base real."""
    return lista(f"Encontrei estas opções de {peca} para o seu veículo. Qual delas você deseja?",
                 [opcao(i.removesuffix(" — sem estoque"), i.endswith(" — sem estoque")) for i in itens])


M26_VALVULAS = m26("válvula", [ADM, ESC])


def m33(peca: str) -> str:
    return f"A quantidade precisa ser um número inteiro de 1 a 999. Qual a quantidade de {peca}?"


def item(n: int, veiculo: str, peca: str, quantidade: int) -> tuple[str, str, int]:
    """Um item da M30 (o número é a posição na lista)."""
    return veiculo, peca, quantidade


def _pendencias(conversa) -> list[str]:
    return conversa.encerrar().read_text(encoding="utf-8-sig").split("=== Pendências da sessão ===\n", 1)[1].splitlines()


def _livina_com_um_item(nova_conversa, roteiro=None):
    conversa = nova_conversa({**ROTEIRO, **(roteiro or {})})
    assert conversa.responder(PEDIDO) == [M10_LIVINA, M26_VALVULAS]
    assert conversa.responder("2") == [m27(ESC)]
    assert conversa.responder("2") == [m39(ESC, 2), M28]
    return conversa


# --- caminho principal --------------------------------------------------------------------------------------------

def test_pedido_completo(nova_conversa, transporte_api, tmp_path):
    conversa = _livina_com_um_item(nova_conversa)
    assert conversa.responder("não") == [m30(item(1, VEICULO_LIVINA, ESC, 2))]
    assert conversa.responder("sim") == [M["M31"]]
    assert conversa.estado == "LIVRE"
    arquivo = tmp_path / "chat" / "21112026_chat_1_pedido_1.json"
    dados = json.loads(arquivo.read_text(encoding="utf-8-sig"))
    assert (dados["sessao"], dados["pedido"], dados["confirmado_em"]) == ("21112026_chat_1.txt", 1, "2026-11-21T10:00:00")
    [unico] = dados["itens"]
    assert unico["quantidade"] == 2 and unico["peca"]["numero"] == "54.485.0071"
    assert unico["peca"]["codigos_produto"] == [5330]  # sem o par #NAC_, que não tem preço e não aparece
    assert unico["veiculo"]["descricao"] == VEICULO_LIVINA and unico["veiculo"]["codigos_aplicacao"] == [15568]
    assert unico["alertas"] == []  # com preço e sem par #NAC_: nada a revisar na peça
    assert unico["preco"] == {
        "moeda": "BRL", "unidade_venda": "conjunto", "pecas_por_unidade_venda": 8,
        "valor_unidade_venda": "49.27", "total_item": "98.54", "codigo_produto": 5330,
        "evidencias": [
            {"tabela": "PRODUTO", "chave": {"CodigoProduto": 5330}, "coluna": "PrecoProduto", "valor_original": 49.27},
            {"tabela": "PRODUTO", "chave": {"CodigoProduto": 5330}, "coluna": "QtdEmbalagem", "valor_original": 8}]}
    assert (dados["moeda"], dados["total_pedido"]) == ("BRL", "98.54")
    bruto = arquivo.read_text(encoding="utf-8-sig")
    assert "Ana" not in bruto and "90000" not in bruto
    caminho = conversa.encerrar()
    conferir_revisao_no_txt(transporte_api, caminho)
    assert "[INFORMATIVA] pedido 1 confirmado: 21112026_chat_1_pedido_1.json e 21112026_chat_1_pedido_1.md (1 item)" in caminho.read_text(encoding="utf-8-sig")


def test_pedido_confirmado_gera_o_md_para_os_vendedores(nova_conversa, tmp_path):
    conversa = _livina_com_um_item(nova_conversa)
    conversa.responder("não")
    conversa.responder("sim")
    md = (tmp_path / "chat" / "21112026_chat_1_pedido_1.md").read_text(encoding="utf-8")
    dados = json.loads((tmp_path / "chat" / "21112026_chat_1_pedido_1.json").read_text(encoding="utf-8"))
    assert md == (
        "## Pedido feito em 21/11/2026, às 10:00:00\n\n"
        "### Cliente\n Nome: Ana Exemplo   \n Telefone: 11 900000000   \n\n"
        "### Itens do Pedido\n"
        "1. Veículo: **NISSAN LIVINA, 2013**   \n"
        "   motor: MR18DE 1.8 16V L4 DOHC, FLEX   \n"
        "   Item: ==VALVULA ESC NISSAN TIDA 18 16V== (54.485.0071)   \n"
        "   Quantidade: 2 conjuntos de 8 peças   \n"
        "   Valor do conjunto: R$ 49,27   \n"
        "   Total: R$ 98,54   \n\n"
        "### Total do pedido: R$ 98,54\n")
    assert dados["total_pedido"] == "98.54"
    pendencias = _pendencias(conversa)
    assert any("21112026_chat_1_pedido_1.md" in linha for linha in pendencias)


def test_md_existente_nao_e_sobrescrito(nova_conversa, tmp_path):
    conversa = _livina_com_um_item(nova_conversa)
    conversa.responder("não")
    existente = tmp_path / "chat" / "21112026_chat_1_pedido_1.md"
    existente.write_text("outro", encoding="utf-8")
    assert conversa.responder("sim") == [M["M22"]]  # falha técnica: a rodada volta atrás
    assert conversa.estado == "VALIDACAO"
    assert existente.read_text(encoding="utf-8") == "outro"
    assert not (tmp_path / "chat" / "21112026_chat_1_pedido_1.json").exists()  # nada gravado pela metade
    assert any("[FALHA] FileExistsError" in linha for linha in _pendencias(conversa))


def test_escolha_direta_quando_tudo_casa(nova_conversa):
    texto = "guia de válvula esc std do Livina 2013"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Livina", "2013", pecas=["guia de válvula esc std"])])})
    assert conversa.responder(texto) == [M10_LIVINA, m27(GUIA_ESC_STD)]


def test_refino_em_texto_na_lista(nova_conversa):
    conversa = nova_conversa(ROTEIRO)
    conversa.responder(PEDIDO)
    assert conversa.responder("a adm") == [m27(ADM)]


LISTA_FRONTIER_2008 = ("O motor do seu veículo é um destes da lista?\n"
                       "1. 4.07 TCE SPRINT 2.8 12V L4 SOHC\n2. M9T - 2.3L 16V DOHC L4\n3. SPRINT EURO 3 2.8 L 12V SOHC L4\n"
                       "4. YD25 SELL 2.5L 16V\n5. YD25DDTI / YD25ETI 2.5L 16V DOHC L4\n6. YD25ETI 2.5 16V L4 DOHC")


def test_varias_pecas_com_quantidade(nova_conversa):
    texto = "2 camisas e 4 guias do Frontier 2008"
    pecas = [PecaPedida(nome="camisas", quantidade="2"), PecaPedida(nome="guias", quantidade="4")]
    conversa = nova_conversa({texto: interp(veiculos=[veic("Frontier", "2008", pecas=pecas)])})
    assert conversa.responder(texto) == [LISTA_FRONTIER_2008]
    camisas = ['CAMISAS DE CILINDRO MWM SPRINT C/ PARACHAMA STD (61.151.080)',
               'CAMISAS DE CILINDRO MWM SPRINT C/ PARACHAMA+0.020" (61.151.280) — sem estoque',
               'CAMISAS DE CILINDRO MWM SPRINT C/ PARACHAMA+0.040" (61.151.480)',
               'CAMISAS DE CILINDRO MWM SPRINT C/ PARACHAMA+0.060" (61.151.680)']
    guias = ["GUIA DE VALVULA MWM SPRINT 4.07/6.07 +0,05 (11.785.980)", "GUIA DE VALVULA MWM SPRINT 4.07/6.07 +0,10 (11.785.180)",
             "GUIA DE VALVULA MWM SPRINT 4.07/6.07 +0,20 (11.785.280) — sem estoque",
             "GUIA DE VALVULA MWM SPRINT 4.07/6.07 +0,30 (11.785.380)", "GUIA DE VALVULA MWM SPRINT 4.07/6.07 +0,50 (11.785.580)",
             "GUIA DE VALVULA MWM SPRINT 4.07/6.07 STD (11.785.080)"]
    assert conversa.responder("1") == [
        "Veículo encontrado com sucesso: NISSAN FRONTIER, 2008, motor 4.07 TCE SPRINT 2.8 12V L4 SOHC, DIESEL.",
        m26("camisas", camisas)]
    assert conversa.responder("1") == [m39(camisas[0].removesuffix(" — sem estoque"), 2), m26("guias", guias)]
    assert conversa.responder("6") == [m39(guias[5], 4), M28]


def test_detalhe_que_nao_casa_vira_m34(nova_conversa):
    texto = "válvula de escape do Livina 2013"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Livina", "2013", pecas=["válvula de escape"])])})
    assert conversa.responder(texto)[1] == lista(
        "Não encontrei exatamente válvula de escape para o seu veículo. Estas são as opções mais próximas. "
        "Alguma delas serve?", [opcao(ADM), opcao(ESC)])
    assert any("[INFORMATIVA] válvula de escape: sem correspondência exata" in p for p in _pendencias(conversa))


def test_peca_nao_encontrada_e_fila(nova_conversa):
    texto = "bronzina e guia do Livina 2013"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Livina", "2013", pecas=["bronzina", "guia"])])})
    respostas = conversa.responder(texto)
    assert respostas[:2] == [M10_LIVINA, f"Não encontramos bronzina para {VEICULO_LIVINA}."]
    assert respostas[2].startswith("Encontrei estas opções de guia para o seu veículo.")
    assert f"[PEÇA NÃO ENCONTRADA] bronzina: {VEICULO_LIVINA}" in _pendencias(conversa)


def test_so_peca_nao_encontrada_vai_para_a_m28(nova_conversa):
    texto = "bronzina do Livina 2013"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Livina", "2013", pecas=["bronzina"])])})
    assert conversa.responder(texto)[1:] == [f"Não encontramos bronzina para {VEICULO_LIVINA}.", M28]
    assert conversa.responder("não") == [M["M36"]]


KICKS_TODOS = [15365, 15366, 15368, 15369, 15370, 15372, 15373, 31383, 31483, 32111, 34585, 34586]
GUIAS_KICKS = ["GUIA DE VALVULA MARCH 1.0 12V / 1.6 16V +0,05 (11.2501.907)",
               "GUIA DE VALVULA MARCH 1.0 12V / 1.6 16V STD (11.2501.007)"]


def test_combustivel_no_pedido_com_conflito_usa_todo_o_motor(nova_conversa, transporte_api):
    texto = "guia de válvula do Kicks 2018 gasolina"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Kicks", "2018", combustivel="gasolina",
                                                           pecas=["guia de válvula"])])})
    respostas = conversa.responder(texto)
    assert respostas[0] == "Veículo encontrado com sucesso: NISSAN KICKS, 2018, motor HR16DE 1.6 16V L4 DOHC, GASOLINA."
    assert respostas[1] == m26("guia de válvula", GUIAS_KICKS)
    assert ("/v1/veiculos/pecas", {"codigos_aplicacao": KICKS_TODOS}) in transporte_api.chamadas
    assert any(p.startswith("[INFORMATIVA] combustível conflitante") for p in _pendencias(conversa))


def test_combustivel_escolhido_na_m9_usa_todo_o_motor(nova_conversa, transporte_api):
    texto = "guia de válvula do Kicks 2018"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Kicks", "2018", pecas=["guia de válvula"])])})
    conversa.responder(texto)
    assert conversa.responder("2")[1].endswith(opcao(GUIAS_KICKS[1]))
    assert ("/v1/veiculos/pecas", {"codigos_aplicacao": KICKS_TODOS}) in transporte_api.chamadas


# --- outro veículo, ajustes e segundo pedido ------------------------------------------------------------------

def test_outro_veiculo_mantem_o_carrinho(nova_conversa):
    kicks = "e a guia de válvula do Kicks 2018"
    conversa = _livina_com_um_item(nova_conversa, {kicks: interp(veiculos=[veic("Kicks", "2018", pecas=["guia de válvula"])])})
    assert conversa.responder(kicks) == [lista(M["M9"], ["FLEX", "GASOLINA"])]
    assert conversa.responder("1")[0] == "Veículo encontrado com sucesso: NISSAN KICKS, 2018, motor HR16DE 1.6 16V L4 DOHC, FLEX."
    assert conversa.responder("2") == [m27(GUIAS_KICKS[1])]
    assert conversa.responder("1") == [m39(GUIAS_KICKS[1], 1), M28]
    assert conversa.responder("não") == [m30(
        item(1, VEICULO_LIVINA, ESC, 2), item(2, "NISSAN KICKS, 2018, motor HR16DE 1.6 16V L4 DOHC, FLEX", GUIAS_KICKS[1], 1))]


def test_outro_veiculo_nao_encontrado_vira_m35(nova_conversa):
    tiida = "e a bronzina do Tiida 2010"
    conversa = _livina_com_um_item(nova_conversa, {tiida: interp(veiculos=[veic("Tiida", "2010", pecas=["bronzina"])])})
    assert conversa.responder(tiida) == [
        "Não encontramos este veículo na base TIIDA, 2010; certifique-se de que os dados estão corretos.", M["M35"]]
    assert conversa.responder("não") == [m30(item(1, VEICULO_LIVINA, ESC, 2))]


def test_sim_na_m28_pede_a_peca(nova_conversa):
    guia = "guia de válvula"
    conversa = _livina_com_um_item(nova_conversa, {guia: interp(pecas_gerais=[guia])})
    assert conversa.responder("sim") == ["Poderia, por favor, me informar a peça desejada?"]
    assert conversa.responder(guia)[0].startswith("Encontrei estas opções de guia de válvula para o seu veículo.")


def test_ajustes_e_esvaziar(nova_conversa):
    conversa = _livina_com_um_item(nova_conversa)
    conversa.responder("não")
    assert conversa.responder("não") == [M["M32"]]
    assert conversa.responder("item 1: 4") == [m30(item(1, VEICULO_LIVINA, ESC, 4))]
    assert conversa.responder("item 7: 4") == [m30(item(1, VEICULO_LIVINA, ESC, 4))]  # inválido: repete
    assert conversa.responder("tirar o 1") == [M["M36"]]
    assert conversa.estado == "LIVRE"


def test_segundo_pedido_na_sessao(nova_conversa, tmp_path):
    guia = "e a guia de válvula?"
    conversa = _livina_com_um_item(nova_conversa, {guia: interp(pecas_gerais=["guia de válvula"])})
    conversa.responder("não")
    conversa.responder("sim")
    assert conversa.responder(guia)[0].startswith("Encontrei estas opções de guia de válvula")
    assert conversa.responder("2") == [m27(GUIA_ADM_STD)]
    assert conversa.responder("1") == [m39(GUIA_ADM_STD, 1), M28]
    assert conversa.responder("não") == [m30(item(1, VEICULO_LIVINA, GUIA_ADM_STD, 1))]
    assert conversa.responder("sim") == [M["M31"]]
    assert sorted(p.name for p in (tmp_path / "chat").glob("*_pedido_*")) == [
        "21112026_chat_1_pedido_1.json", "21112026_chat_1_pedido_1.md",
        "21112026_chat_1_pedido_2.json", "21112026_chat_1_pedido_2.md"]


# --- tentativas inválidas e respostas especiais -------------------------------------------------------------------

OI = {"oi": interp("saudacao")}


def test_tres_invalidas_na_escolha_da_peca(nova_conversa):
    conversa = nova_conversa({**ROTEIRO, **OI})
    conversa.responder(PEDIDO)
    assert conversa.responder("oi") == [M26_VALVULAS]
    assert conversa.responder("9") == [M26_VALVULAS]  # fora da lista
    assert conversa.responder("oi") == ["A peça válvula não entrou no pedido.", M28]


def test_negativa_na_lista_recusa_a_peca(nova_conversa):
    conversa = nova_conversa(ROTEIRO)
    conversa.responder(PEDIDO)
    assert conversa.responder("nenhuma") == ["A peça válvula não entrou no pedido.", M28]


def test_tres_invalidas_na_quantidade(nova_conversa):
    conversa = nova_conversa({**ROTEIRO, **OI})
    conversa.responder(PEDIDO)
    conversa.responder("2")
    assert conversa.responder("0") == [m33(ESC)]
    assert conversa.responder("oi") == [m33(ESC)]
    assert conversa.responder("1000") == ["A peça válvula não entrou no pedido.", M28]


def test_quantidade_por_extenso(nova_conversa):
    conversa = nova_conversa(ROTEIRO)
    conversa.responder(PEDIDO)
    conversa.responder("2")
    assert conversa.responder("duas unidades") == [m39(ESC, 2), M28]


def test_pergunta_na_quantidade_nao_conta_tentativa(nova_conversa):
    pergunta = "vocês trabalham com Riosulense?"
    conversa = nova_conversa({**ROTEIRO, pergunta: interp("pergunta", perguntas=[perg("fornecedor", "Riosulense")])})
    conversa.responder(PEDIDO)
    conversa.responder("2")
    for _ in range(3):
        assert conversa.responder(pergunta) == ["Sim. " + M["M13"], m27(ESC)]
    assert conversa.responder("3") == [m39(ESC, 3), M28]


def test_tres_invalidas_na_m28(nova_conversa):
    conversa = _livina_com_um_item(nova_conversa, OI)
    assert conversa.responder("oi") == [M28]
    assert conversa.responder("oi") == [M28]
    assert conversa.responder("oi") == [m30(item(1, VEICULO_LIVINA, ESC, 2))]


def test_tres_invalidas_na_validacao_e_no_ajuste(nova_conversa):
    conversa = _livina_com_um_item(nova_conversa, OI)
    validacao = conversa.responder("não")
    assert conversa.responder("não") == [M["M32"]]
    assert [conversa.responder("oi") for _ in range(3)] == [[M["M32"]], [M["M32"]], validacao]
    assert [conversa.responder("oi") for _ in range(3)] == [validacao, validacao, [M["M38"]]]
    assert conversa.estado == "LIVRE"


def test_sessao_encerrada_sem_confirmar(nova_conversa, tmp_path):
    conversa = _livina_com_um_item(nova_conversa)
    pendencias = _pendencias(conversa)
    assert not list((tmp_path / "chat").glob("*_pedido_*.json"))
    assert f"[INFORMATIVA] pedido não confirmado (sessão encerrada): {linha_item(1, VEICULO_LIVINA, ESC, 2)}" in pendencias


class _TransporteControlado:
    def __init__(self, base):
        self.base, self.falhar = base, False

    def __call__(self, caminho, parametros, corpo=None):
        if self.falhar and caminho == "/v1/veiculos/pecas":
            raise FalhaTecnica("falha simulada nas peças")
        return self.base(caminho, parametros, corpo)


def test_falha_na_busca_de_pecas_desfaz_a_rodada(nova_conversa, transporte_api):
    transporte = _TransporteControlado(transporte_api)
    conversa = nova_conversa(ROTEIRO, transporte=transporte)
    transporte.falhar = True
    assert conversa.responder(PEDIDO) == [M["M22"]]
    assert conversa.estado == "LIVRE"
    transporte.falhar = False
    assert conversa.responder(PEDIDO) == [M10_LIVINA, M26_VALVULAS]


# --- preço no pedido (regra do usuário de 2026-12-06) -------------------------------------------------------------

class _TransporteAlterado:
    """A API real, com os produtos da busca por veículo alterados (casos que a base não tem nas peças exibidas)."""

    def __init__(self, base, alterar):
        self.base, self.alterar = base, alterar

    def __call__(self, caminho, parametros, corpo=None):
        status, resposta = self.base(caminho, parametros, corpo)
        if caminho == "/v1/veiculos/pecas" and status == 200:
            resposta = copy.deepcopy(resposta)
            for produto in resposta["dados"]:
                if produto["codigo_produto"] == 5330:  # válvula ESC do Livina
                    self.alterar(produto)
        return status, resposta


def _preco_zerado(produto):
    produto["preco"].update(original=0.0, normalizado="0")


def _embalagem_ausente(produto):
    produto["qtd_embalagem"].update(original=None, normalizado=None)


@pytest.mark.parametrize("alterar", [_preco_zerado, _embalagem_ausente])
def test_opcao_sem_preco_confiavel_marcada_e_nao_entra(nova_conversa, transporte_api, alterar):
    conversa = nova_conversa(ROTEIRO, transporte=_TransporteAlterado(transporte_api, alterar))
    assert conversa.responder(PEDIDO) == [M10_LIVINA, lista(
        "Encontrei estas opções de válvula para o seu veículo. Qual delas você deseja?",
        [opcao(ADM), f"{ESC} — preço indisponível"])]
    assert conversa.responder("2") == [f"Não temos o preço de {ESC} confirmado. A peça não entrou no pedido.", M28]
    pendencias = _pendencias(conversa)
    assert any(p.startswith(f"[REVISÃO] preço não confirmado para {ESC}") and "5330" in p for p in pendencias)
    assert "[INFORMATIVA] válvula: sem preço confirmado (54.485.0071); não entrou no pedido" in pendencias


def test_produto_vendido_por_unidade(nova_conversa, transporte_api, tmp_path):
    def por_unidade(produto):
        produto["qtd_embalagem"].update(original=1, normalizado=1)

    conversa = nova_conversa(ROTEIRO, transporte=_TransporteAlterado(transporte_api, por_unidade))
    assert conversa.responder(PEDIDO)[1].endswith(f"2. {ESC} — R$ 49,27 a unidade")
    assert conversa.responder("2") == [f"Qual a quantidade de {ESC}? Preço unitário: R$ 49,27."]
    assert conversa.responder("3") == [f"Incluído no pedido: {ESC}, quantidade 3, R$ 49,27 cada, total R$ 147,81.", M28]
    assert conversa.responder("não") == ["\n".join([
        "Confira o seu pedido:", f"Item 1, {VEICULO_LIVINA}, {ESC}, quantidade 3, valor unitário R$ 49,27, total R$ 147,81",
        "Total do pedido: R$ 147,81", "Confirma o pedido?"])]
    conversa.responder("sim")
    dados = json.loads((tmp_path / "chat" / "21112026_chat_1_pedido_1.json").read_text(encoding="utf-8"))
    assert dados["itens"][0]["preco"]["unidade_venda"] == "unidade"


def test_total_do_pedido_com_dois_itens_e_ajuste(nova_conversa):
    guia = "e a guia de válvula?"
    conversa = _livina_com_um_item(nova_conversa, {guia: interp(pecas_gerais=["guia de válvula"])})
    conversa.responder(guia)
    conversa.responder("2")
    conversa.responder("3")
    assert conversa.responder("não") == [m30((VEICULO_LIVINA, ESC, 2), (VEICULO_LIVINA, GUIA_ADM_STD, 3))]
    assert m30((VEICULO_LIVINA, ESC, 2), (VEICULO_LIVINA, GUIA_ADM_STD, 3)).endswith(
        "Total do pedido: R$ 130,73\nConfirma o pedido?")  # 2 × 49,27 + 3 × 10,73
    conversa.responder("não")
    assert conversa.responder("item 2: 1") == [m30((VEICULO_LIVINA, ESC, 2), (VEICULO_LIVINA, GUIA_ADM_STD, 1))]


# --- revisões finais dos branches: reproduções ------------------------------------------------------------------

def test_pedido_novo_na_lista_nao_vira_refino(nova_conversa):
    novo = "e o anel 0,50?"
    conversa = nova_conversa({**ROTEIRO, novo: interp(pecas_gerais=["anel 0,50"])})
    conversa.responder(PEDIDO)
    assert conversa.responder(novo) == [f"Não encontramos anel 0,50 para {VEICULO_LIVINA}.", M28]
    assert not any("escolha do usuário" in p and "válvula" in p for p in _pendencias(conversa))


def test_quantidade_negativa_vira_m33(nova_conversa):
    conversa = nova_conversa(ROTEIRO)
    conversa.responder(PEDIDO)
    conversa.responder("2")
    assert conversa.responder("-5") == [m33(ESC)]


@pytest.mark.parametrize("resposta", ["2 válvulas", "quantidade 2", "2 por favor"])
def test_quantidade_com_o_nome_da_peca(nova_conversa, resposta):
    conversa = nova_conversa(ROTEIRO)
    conversa.responder(PEDIDO)
    conversa.responder("2")
    chamadas = len(conversa.interpretador_falso.chamadas)
    assert conversa.responder(resposta) == [m39(ESC, 2), M28]
    assert len(conversa.interpretador_falso.chamadas) == chamadas


def test_sim_na_m34_com_uma_opcao_escolhe(nova_conversa):
    texto = "válvula adm std do Livina 2013"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Livina", "2013", pecas=["válvula adm std"])])})
    assert conversa.responder(texto)[1] == lista(
        "Não encontrei exatamente válvula adm std para o seu veículo. Estas são as opções mais próximas. "
        "Alguma delas serve?", [opcao(ADM)])
    assert conversa.responder("sim") == [m27(ADM)]


def test_m20_com_carrinho_mantem_a_lista_aberta(nova_conversa):
    frontier, motor = "e a bronzina do Frontier 2008", "é o YD25ETI 2.5 16V L4 DOHC"
    conversa = _livina_com_um_item(nova_conversa, {
        frontier: interp(veiculos=[veic("Frontier", "2008", pecas=["bronzina"])]), "não sei": interp("nao_sei"),
        motor: interp("outra")})
    conversa.responder(frontier)
    assert conversa.responder("não sei") == [M["M20"], M["M35"]]
    assert conversa.responder(motor) == [lista(M["M8"], ["YD25DDTI / YD25ETI 2.5L 16V DOHC L4",
                                                         "YD25ETI 2.5 16V L4 DOHC"])]


def test_sim_na_m35_pede_o_veiculo_e_a_peca(nova_conversa):
    tiida = "e a bronzina do Tiida 2010"
    conversa = _livina_com_um_item(nova_conversa, {tiida: interp(veiculos=[veic("Tiida", "2010", pecas=["bronzina"])])})
    conversa.responder(tiida)
    assert conversa.responder("sim") == [
        "Poderia, por favor, me informar o modelo do veículo, o ano de fabricação e a peça desejada?"]


def test_json_do_veiculo_com_evidencia_e_conflito(nova_conversa, tmp_path):
    texto = "guia de válvula do Kicks 2018 gasolina"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Kicks", "2018", combustivel="gasolina",
                                                           pecas=["guia de válvula"])])})
    conversa.responder(texto)
    for resposta in ("2", "1", "não", "sim"):
        conversa.responder(resposta)
    veiculo = json.loads((tmp_path / "chat" / "21112026_chat_1_pedido_1.json").read_text(encoding="utf-8-sig"))[
        "itens"][0]["veiculo"]
    assert sorted(a["codigo_aplicacao"] for a in veiculo["aplicacoes"]) == KICKS_TODOS
    assert all(a["combustivel"]["evidencia"]["coluna"] == "Combustivel" for a in veiculo["aplicacoes"])
    assert [a["codigo"] for a in veiculo["alertas"]] == ["COMBUSTIVEL_CONFLITANTE"]
    assert "usuário" in veiculo["origem"]["modelo"] and "usuário" in veiculo["origem"]["ano"]


# --- sessão real (2026-11-28): o Gemini repete o veículo do contexto -------------------------------------------

def test_peca_nova_com_o_veiculo_do_contexto_repetido_pela_llm(nova_conversa, transporte_api):
    """O contexto enviado à LLM traz modelo e ano do pedido atual; o Gemini real os devolve em `veiculos` mesmo sem
    estarem na mensagem ("válvula"). Só vale o que está no texto do usuário: é peça nova no mesmo veículo."""
    pedido = "Preciso de um pistão para o March 2017"
    conversa = nova_conversa({pedido: interp(veiculos=[veic("March", "2017", pecas=["pistão"])]),
                              "válvula": interp(veiculos=[veic("March", "2017", pecas=["válvula"])])})
    assert conversa.responder(pedido)[0].startswith(M["M8"])
    respostas = conversa.responder("3")
    assert respostas[1:] == ["Não encontramos pistão para NISSAN MARCH, 2017, motor HR16 - 1.6L 16V DOHC L4, FLEX.", M28]
    buscas = sum(1 for caminho, _ in transporte_api.chamadas if caminho == "/v1/veiculos/motorizacoes")
    assert conversa.responder("válvula")[0].startswith("Encontrei estas opções de válvula para o seu veículo.")
    assert sum(1 for caminho, _ in transporte_api.chamadas if caminho == "/v1/veiculos/motorizacoes") == buscas
