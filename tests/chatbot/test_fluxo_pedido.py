"""Fase realizar_pedido na conversa, sobre a base real (API em processo, LLM simulada)."""

import json

import pytest
from apoio_chatbot import EstoqueSimulado, conferir_revisao_no_txt, interp, perg, veic

from chatbot_vendas.erros import FalhaTecnica
from chatbot_vendas.interpretacao import PecaPedida
from chatbot_vendas.mensagens import MENSAGENS as M

pytestmark = pytest.mark.base_real


@pytest.fixture
def transporte_api(transporte_api_precificado):
    """Conversas do fluxo do pedido, não do estoque nem da regra de preço: as bronzinas da base real não têm preço
    (ficam fora da busca) nem estoque. Usam a cópia precificada da base e estoque simulado (999); o estoque real e a
    regra de preço são testados em test_fluxo_estoque.py e nos testes da API."""
    return EstoqueSimulado(transporte_api_precificado)

SENTRA = "bronzina do Sentra 2016"
ROTEIRO_SENTRA = {SENTRA: interp(veiculos=[veic("Sentra", "2016", pecas=["bronzina"])])}
M10_SENTRA = "Veículo encontrado com sucesso: NISSAN SENTRA, 2016, motor CVVTCS 2.0 L 16V DOHC L4, FLEX."
VEICULO_SENTRA = "NISSAN SENTRA, 2016, motor CVVTCS 2.0 L 16V DOHC L4, FLEX"
BIELA_STD = "BRONZINA BIELA NISSAN 1.8 16V / 2.0 16V MR18DE STD (55.386.007)"
MANCAL_STD = "BRONZINA MANCAL NISSAN 1.8 16V/2.0 16V STD (55.456.007)"
OPCOES_SENTRA = ["BRONZINA BIELA NISSAN 1.8 16V / 2.0 16V MR18DE +0,25 (55.386.107)", BIELA_STD,
                 "BRONZINA MANCAL NISSAN 1.8 16V/2.0 16V +0,25 (55.456.107)",
                 "BRONZINA MANCAL NISSAN 1.8 16V/2.0 16V +0,50 (55.456.207)", MANCAL_STD]
M28 = M["M28"]


def lista(cabecalho: str, itens: list[str]) -> str:
    return "\n".join([cabecalho, *(f"{i}. {item}" for i, item in enumerate(itens, start=1))])


M26_SENTRA = lista("Encontrei estas opções de bronzina para o seu veículo. Qual delas você deseja?", OPCOES_SENTRA)


def m27(peca: str) -> str:
    return f"Qual a quantidade de {peca}?"


def m33(peca: str) -> str:
    return f"A quantidade precisa ser um número inteiro de 1 a 999. Qual a quantidade de {peca}?"


def m39(peca: str, quantidade: int) -> str:
    return f"Incluído no pedido: {peca}, quantidade {quantidade}."


def m30(*linhas: str) -> str:
    return "\n".join(["Confira o seu pedido:", *linhas, "Confirma o pedido?"])


def item(n: int, veiculo: str, peca: str, quantidade: int) -> str:
    return f"Item {n}, {veiculo}, {peca}, quantidade {quantidade}"


def _pendencias(conversa) -> list[str]:
    return conversa.encerrar().read_text(encoding="utf-8-sig").split("=== Pendências da sessão ===\n", 1)[1].splitlines()


def _sentra_com_um_item(nova_conversa, roteiro=None):
    conversa = nova_conversa({**ROTEIRO_SENTRA, **(roteiro or {})})
    assert conversa.responder(SENTRA) == [M10_SENTRA, M26_SENTRA]
    assert conversa.responder("2") == [m27(BIELA_STD)]
    assert conversa.responder("2") == [m39(BIELA_STD, 2), M28]
    return conversa


# --- caminho principal --------------------------------------------------------------------------------------------

def test_pedido_completo_do_sentra(nova_conversa, transporte_api, tmp_path):
    conversa = _sentra_com_um_item(nova_conversa)
    assert conversa.responder("não") == [m30(item(1, VEICULO_SENTRA, BIELA_STD, 2))]
    assert conversa.responder("sim") == [M["M31"]]
    assert conversa.estado == "LIVRE"
    arquivo = tmp_path / "chat" / "21112026_chat_1_pedido_1.json"
    dados = json.loads(arquivo.read_text(encoding="utf-8-sig"))
    assert (dados["sessao"], dados["pedido"], dados["confirmado_em"]) == ("21112026_chat_1.txt", 1, "2026-11-21T10:00:00")
    [unico] = dados["itens"]
    assert unico["quantidade"] == 2 and unico["peca"]["numero"] == "55.386.007"
    assert len(unico["peca"]["codigos_produto"]) == 2
    assert unico["veiculo"]["descricao"] == VEICULO_SENTRA and unico["veiculo"]["codigos_aplicacao"] == [34568, 34569, 34570]
    # cópia precificada da base: só a duplicidade do par #NAC_ continua (o PRECO_AUSENTE some com o preço)
    assert {a["codigo"] for a in unico["alertas"]} == {"POSSIVEL_PRODUTO_DUPLICADO"}
    bruto = arquivo.read_text(encoding="utf-8-sig")
    assert "Ana" not in bruto and "90000" not in bruto
    caminho = conversa.encerrar()
    conferir_revisao_no_txt(transporte_api, caminho)
    assert "[INFORMATIVA] pedido 1 confirmado: 21112026_chat_1_pedido_1.json (1 item)" in caminho.read_text(encoding="utf-8-sig")


def test_escolha_direta_quando_tudo_casa(nova_conversa):
    texto = "bronzina biela std do Sentra 2016"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Sentra", "2016", pecas=["bronzina biela std"])])})
    assert conversa.responder(texto) == [M10_SENTRA, m27(BIELA_STD)]


def test_refino_em_texto_na_lista(nova_conversa):
    conversa = nova_conversa(ROTEIRO_SENTRA)
    conversa.responder(SENTRA)
    assert conversa.responder("a de mancal std") == [m27(MANCAL_STD)]


def test_varias_pecas_com_quantidade(nova_conversa):
    texto = "2 bronzinas e 4 anéis do Frontier 2008 YD25ETI"
    pecas = [PecaPedida(nome="bronzinas", quantidade="2"), PecaPedida(nome="anéis", quantidade="4")]
    conversa = nova_conversa({texto: interp(veiculos=[veic("Frontier", "2008", "YD25ETI", pecas=pecas)])})
    assert conversa.responder(texto) == [lista(M["M8"], ["YD25DDTI / YD25ETI 2.5L 16V DOHC L4", "YD25ETI 2.5 16V L4 DOHC"])]
    mancal = ["BRONZINA MANCAL NISSAN 2.5 16V YD25D +0,25 (55.455.107)",
              "BRONZINA MANCAL NISSAN 2.5 16V YD25D +0,50 (55.455.207)",
              "BRONZINA MANCAL NISSAN 2.5 16V YD25D STD (55.455.007)"]
    aneis = ["ANEL DE PISTAO NISSAN FRONTIER 2.5L TURBO DIESEL 16V +0,50 (58.263.5071)",
             "ANEL DE PISTAO NISSAN FRONTIER 2.5L TURBO DIESEL 16V STD (58.263.0071)"]
    assert conversa.responder("2") == [
        "Veículo encontrado com sucesso: NISSAN FRONTIER, 2008, motor YD25ETI 2.5 16V L4 DOHC, DIESEL.",
        lista("Encontrei estas opções de bronzinas para o seu veículo. Qual delas você deseja?", mancal)]
    assert conversa.responder("3") == [
        m39(mancal[2], 2), lista("Encontrei estas opções de anéis para o seu veículo. Qual delas você deseja?", aneis)]
    assert conversa.responder("2") == [m39(aneis[1], 4), M28]


def test_detalhe_que_nao_casa_vira_m34(nova_conversa):
    texto = "bronzina de biela do Frontier 2008 YD25ETI"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Frontier", "2008", "YD25ETI",
                                                           pecas=["bronzina de biela"])])})
    conversa.responder(texto)
    respostas = conversa.responder("2")
    assert respostas[1].startswith(
        "Não encontrei exatamente bronzina de biela para o seu veículo. Estas são as opções mais próximas. "
        "Alguma delas serve?\n1. BRONZINA MANCAL NISSAN 2.5 16V YD25D +0,25 (55.455.107)")
    assert any("[INFORMATIVA] bronzina de biela: sem correspondência exata" in p for p in _pendencias(conversa))


def test_peca_nao_encontrada_e_fila(nova_conversa):
    texto = "bronzina e anel do Livina 2013"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Livina", "2013", pecas=["bronzina", "anel"])])})
    respostas = conversa.responder(texto)
    assert respostas[:2] == ["Veículo encontrado com sucesso: NISSAN LIVINA, 2013, motor MR18DE 1.8 16V L4 DOHC, FLEX.",
                             "Não encontramos bronzina para NISSAN LIVINA, 2013, motor MR18DE 1.8 16V L4 DOHC, FLEX."]
    assert respostas[2].startswith("Encontrei estas opções de anel para o seu veículo.")
    assert "[PEÇA NÃO ENCONTRADA] bronzina: NISSAN LIVINA, 2013, motor MR18DE 1.8 16V L4 DOHC, FLEX" in _pendencias(conversa)


def test_so_peca_nao_encontrada_vai_para_a_m28(nova_conversa):
    texto = "bronzina do Livina 2013"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Livina", "2013", pecas=["bronzina"])])})
    assert conversa.responder(texto)[1:] == [
        "Não encontramos bronzina para NISSAN LIVINA, 2013, motor MR18DE 1.8 16V L4 DOHC, FLEX.", M28]
    assert conversa.responder("não") == [M["M36"]]


KICKS_TODOS = [15365, 15366, 15368, 15369, 15370, 15372, 15373, 31383, 31483, 32111, 34585, 34586]
BRONZINAS_KICKS = ["BRONZINA BIELA NISSAN 1.6 16V HR16DE +0,50 (55.387.207)",
                   "BRONZINA BIELA NISSAN 1.6 16V HR16DE STD (55.387.007)"]


def test_combustivel_no_pedido_com_conflito_usa_todo_o_motor(nova_conversa, transporte_api):
    texto = "bronzina do Kicks 2018 gasolina"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Kicks", "2018", combustivel="gasolina",
                                                           pecas=["bronzina"])])})
    respostas = conversa.responder(texto)
    assert respostas[0] == "Veículo encontrado com sucesso: NISSAN KICKS, 2018, motor HR16DE 1.6 16V L4 DOHC, GASOLINA."
    assert respostas[1] == lista("Encontrei estas opções de bronzina para o seu veículo. Qual delas você deseja?",
                                 BRONZINAS_KICKS)
    assert ("/v1/veiculos/pecas", {"codigos_aplicacao": KICKS_TODOS}) in transporte_api.chamadas
    assert any(p.startswith("[INFORMATIVA] combustível conflitante") for p in _pendencias(conversa))


def test_combustivel_escolhido_na_m9_usa_todo_o_motor(nova_conversa, transporte_api):
    texto = "bronzina do Kicks 2018"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Kicks", "2018", pecas=["bronzina"])])})
    conversa.responder(texto)
    assert conversa.responder("2")[1].endswith(BRONZINAS_KICKS[1])
    assert ("/v1/veiculos/pecas", {"codigos_aplicacao": KICKS_TODOS}) in transporte_api.chamadas


# --- outro veículo, ajustes e segundo pedido ------------------------------------------------------------------

def test_outro_veiculo_mantem_o_carrinho(nova_conversa):
    kicks = "e a bronzina do Kicks 2018"
    conversa = _sentra_com_um_item(nova_conversa, {kicks: interp(veiculos=[veic("Kicks", "2018", pecas=["bronzina"])])})
    assert conversa.responder(kicks) == [lista(M["M9"], ["FLEX", "GASOLINA"])]
    assert conversa.responder("1")[0] == "Veículo encontrado com sucesso: NISSAN KICKS, 2018, motor HR16DE 1.6 16V L4 DOHC, FLEX."
    assert conversa.responder("2") == [m27(BRONZINAS_KICKS[1])]
    assert conversa.responder("1") == [m39(BRONZINAS_KICKS[1], 1), M28]
    assert conversa.responder("não") == [m30(
        item(1, VEICULO_SENTRA, BIELA_STD, 2),
        item(2, "NISSAN KICKS, 2018, motor HR16DE 1.6 16V L4 DOHC, FLEX", BRONZINAS_KICKS[1], 1))]


def test_outro_veiculo_nao_encontrado_vira_m35(nova_conversa):
    tiida = "e a bronzina do Tiida 2010"
    conversa = _sentra_com_um_item(nova_conversa, {tiida: interp(veiculos=[veic("Tiida", "2010", pecas=["bronzina"])])})
    assert conversa.responder(tiida) == [
        "Não encontramos este veículo na base TIIDA, 2010; certifique-se de que os dados estão corretos.", M["M35"]]
    assert conversa.responder("não") == [m30(item(1, VEICULO_SENTRA, BIELA_STD, 2))]


def test_sim_na_m28_pede_a_peca(nova_conversa):
    mancal = "bronzina de mancal"
    conversa = _sentra_com_um_item(nova_conversa, {mancal: interp(pecas_gerais=[mancal])})
    assert conversa.responder("sim") == ["Poderia, por favor, me informar a peça desejada?"]
    assert conversa.responder(mancal)[0].startswith("Encontrei estas opções de bronzina de mancal para o seu veículo.")


def test_ajustes_e_esvaziar(nova_conversa):
    conversa = _sentra_com_um_item(nova_conversa)
    conversa.responder("não")
    assert conversa.responder("não") == [M["M32"]]
    assert conversa.responder("item 1: 4") == [m30(item(1, VEICULO_SENTRA, BIELA_STD, 4))]
    assert conversa.responder("item 7: 4") == [m30(item(1, VEICULO_SENTRA, BIELA_STD, 4))]  # inválido: repete
    assert conversa.responder("tirar o 1") == [M["M36"]]
    assert conversa.estado == "LIVRE"


def test_segundo_pedido_na_sessao(nova_conversa, tmp_path):
    mancal = "e a bronzina de mancal?"
    conversa = _sentra_com_um_item(nova_conversa, {mancal: interp(pecas_gerais=["bronzina de mancal"])})
    conversa.responder("não")
    conversa.responder("sim")
    respostas = conversa.responder(mancal)
    assert respostas[0].startswith("Encontrei estas opções de bronzina de mancal")
    assert conversa.responder("3") == [m27(MANCAL_STD)]
    assert conversa.responder("1") == [m39(MANCAL_STD, 1), M28]
    assert conversa.responder("não") == [m30(item(1, VEICULO_SENTRA, MANCAL_STD, 1))]
    assert conversa.responder("sim") == [M["M31"]]
    assert sorted(p.name for p in (tmp_path / "chat").glob("*_pedido_*.json")) == [
        "21112026_chat_1_pedido_1.json", "21112026_chat_1_pedido_2.json"]


# --- tentativas inválidas e respostas especiais -------------------------------------------------------------------

OI = {"oi": interp("saudacao")}


def test_tres_invalidas_na_escolha_da_peca(nova_conversa):
    conversa = nova_conversa({**ROTEIRO_SENTRA, **OI})
    conversa.responder(SENTRA)
    assert conversa.responder("oi") == [M26_SENTRA]
    assert conversa.responder("9") == [M26_SENTRA]  # fora da lista
    assert conversa.responder("oi") == ["A peça bronzina não entrou no pedido.", M28]


def test_negativa_na_lista_recusa_a_peca(nova_conversa):
    conversa = nova_conversa(ROTEIRO_SENTRA)
    conversa.responder(SENTRA)
    assert conversa.responder("nenhuma") == ["A peça bronzina não entrou no pedido.", M28]


def test_tres_invalidas_na_quantidade(nova_conversa):
    conversa = nova_conversa({**ROTEIRO_SENTRA, **OI})
    conversa.responder(SENTRA)
    conversa.responder("2")
    assert conversa.responder("0") == [m33(BIELA_STD)]
    assert conversa.responder("oi") == [m33(BIELA_STD)]
    assert conversa.responder("1000") == ["A peça bronzina não entrou no pedido.", M28]


def test_quantidade_por_extenso(nova_conversa):
    conversa = nova_conversa(ROTEIRO_SENTRA)
    conversa.responder(SENTRA)
    conversa.responder("2")
    assert conversa.responder("duas unidades") == [m39(BIELA_STD, 2), M28]


def test_pergunta_na_quantidade_nao_conta_tentativa(nova_conversa):
    pergunta = "vocês trabalham com Riosulense?"
    conversa = nova_conversa({**ROTEIRO_SENTRA, pergunta: interp("pergunta", perguntas=[perg("fornecedor", "Riosulense")])})
    conversa.responder(SENTRA)
    conversa.responder("2")
    for _ in range(3):
        assert conversa.responder(pergunta) == ["Sim. " + M["M13"], m27(BIELA_STD)]
    assert conversa.responder("3") == [m39(BIELA_STD, 3), M28]


def test_tres_invalidas_na_m28(nova_conversa):
    conversa = _sentra_com_um_item(nova_conversa, OI)
    assert conversa.responder("oi") == [M28]
    assert conversa.responder("oi") == [M28]
    assert conversa.responder("oi") == [m30(item(1, VEICULO_SENTRA, BIELA_STD, 2))]


def test_tres_invalidas_na_validacao_e_no_ajuste(nova_conversa):
    conversa = _sentra_com_um_item(nova_conversa, OI)
    validacao = conversa.responder("não")
    assert conversa.responder("não") == [M["M32"]]
    assert [conversa.responder("oi") for _ in range(3)] == [[M["M32"]], [M["M32"]], validacao]
    assert [conversa.responder("oi") for _ in range(3)] == [validacao, validacao, [M["M38"]]]
    assert conversa.estado == "LIVRE"


def test_sessao_encerrada_sem_confirmar(nova_conversa, tmp_path):
    conversa = _sentra_com_um_item(nova_conversa)
    pendencias = _pendencias(conversa)
    assert not list((tmp_path / "chat").glob("*_pedido_*.json"))
    assert (f"[INFORMATIVA] pedido não confirmado (sessão encerrada): "
            f"{item(1, VEICULO_SENTRA, BIELA_STD, 2)}") in pendencias


class _TransporteControlado:
    def __init__(self, base):
        self.base, self.falhar = base, False

    def __call__(self, caminho, parametros, corpo=None):
        if self.falhar and caminho == "/v1/veiculos/pecas":
            raise FalhaTecnica("falha simulada nas peças")
        return self.base(caminho, parametros, corpo)


def test_falha_na_busca_de_pecas_desfaz_a_rodada(nova_conversa, transporte_api):
    transporte = _TransporteControlado(transporte_api)
    conversa = nova_conversa(ROTEIRO_SENTRA, transporte=transporte)
    transporte.falhar = True
    assert conversa.responder(SENTRA) == [M["M22"]]
    assert conversa.estado == "LIVRE"
    transporte.falhar = False
    assert conversa.responder(SENTRA) == [M10_SENTRA, M26_SENTRA]


# --- revisão final do branch: reproduções ------------------------------------------------------------------------

def test_pedido_novo_na_lista_nao_vira_refino(nova_conversa):
    novo = "e o anel 0,50?"
    conversa = nova_conversa({**ROTEIRO_SENTRA, novo: interp(pecas_gerais=["anel 0,50"])})
    conversa.responder(SENTRA)
    assert conversa.responder(novo) == [f"Não encontramos anel 0,50 para {VEICULO_SENTRA}.", M28]
    assert not any("escolha do usuário" in p and "bronzina" in p for p in _pendencias(conversa))


def test_quantidade_negativa_vira_m33(nova_conversa):
    conversa = nova_conversa(ROTEIRO_SENTRA)
    conversa.responder(SENTRA)
    conversa.responder("2")
    assert conversa.responder("-5") == [m33(BIELA_STD)]


@pytest.mark.parametrize("resposta", ["2 bronzinas", "quantidade 2", "2 por favor"])
def test_quantidade_com_o_nome_da_peca(nova_conversa, resposta):
    conversa = nova_conversa(ROTEIRO_SENTRA)
    conversa.responder(SENTRA)
    conversa.responder("2")
    chamadas = len(conversa.interpretador_falso.chamadas)
    assert conversa.responder(resposta) == [m39(BIELA_STD, 2), M28]
    assert len(conversa.interpretador_falso.chamadas) == chamadas


def test_sim_na_m34_com_uma_opcao_escolhe(nova_conversa):
    texto = "pistão std do Livina 2013"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Livina", "2013", pecas=["pistão std"])])})
    anel = "ANEL DE PISTAO RENAULT / NISSAN 2.0 16V STD (58.257.0311)"
    assert conversa.responder(texto)[1] == lista(
        "Não encontrei exatamente pistão std para o seu veículo. Estas são as opções mais próximas. "
        "Alguma delas serve?", [anel])
    assert conversa.responder("sim") == [m27(anel)]


def test_m20_com_carrinho_mantem_a_lista_aberta(nova_conversa):
    frontier, motor = "e a bronzina do Frontier 2008", "é o YD25ETI 2.5 16V L4 DOHC"
    conversa = _sentra_com_um_item(nova_conversa, {
        frontier: interp(veiculos=[veic("Frontier", "2008", pecas=["bronzina"])]), "não sei": interp("nao_sei"),
        motor: interp("outra")})
    conversa.responder(frontier)
    assert conversa.responder("não sei") == [M["M20"], M["M35"]]
    assert conversa.responder(motor) == [lista(M["M8"], ["YD25DDTI / YD25ETI 2.5L 16V DOHC L4",
                                                         "YD25ETI 2.5 16V L4 DOHC"])]


def test_sim_na_m35_pede_o_veiculo_e_a_peca(nova_conversa):
    tiida = "e a bronzina do Tiida 2010"
    conversa = _sentra_com_um_item(nova_conversa, {tiida: interp(veiculos=[veic("Tiida", "2010", pecas=["bronzina"])])})
    conversa.responder(tiida)
    assert conversa.responder("sim") == [
        "Poderia, por favor, me informar o modelo do veículo, o ano de fabricação e a peça desejada?"]


def test_json_do_veiculo_com_evidencia_e_conflito(nova_conversa, tmp_path):
    texto = "bronzina do Kicks 2018 gasolina"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Kicks", "2018", combustivel="gasolina",
                                                           pecas=["bronzina"])])})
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
    estarem na mensagem ("bronzina"). Só vale o que está no texto do usuário: é peça nova no mesmo veículo."""
    pedido = "Preciso de um pistão para o March 2017"
    conversa = nova_conversa({pedido: interp(veiculos=[veic("March", "2017", pecas=["pistão"])]),
                              "bronzina": interp(veiculos=[veic("March", "2017", pecas=["bronzina"])])})
    assert conversa.responder(pedido)[0].startswith(M["M8"])
    respostas = conversa.responder("3")
    assert respostas[1:] == ["Não encontramos pistão para NISSAN MARCH, 2017, motor HR16 - 1.6L 16V DOHC L4, FLEX.", M28]
    buscas = sum(1 for caminho, _ in transporte_api.chamadas if caminho == "/v1/veiculos/motorizacoes")
    assert conversa.responder("bronzina")[0].startswith("Encontrei estas opções de bronzina para o seu veículo.")
    assert sum(1 for caminho, _ in transporte_api.chamadas if caminho == "/v1/veiculos/motorizacoes") == buscas
