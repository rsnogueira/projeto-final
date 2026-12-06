"""Respostas às listas (M8, M9, M18), tentativas inválidas, M20/M24, reaproveitamento e mais de um veículo."""

import pytest
from apoio_chatbot import EstoqueSimulado, conferir_revisao_no_txt, interp, perg, veic

from chatbot_vendas.erros import FalhaTecnica
from chatbot_vendas.mensagens import MENSAGENS as M

pytestmark = pytest.mark.base_real


@pytest.fixture
def transporte_api(transporte_api_precificado):
    """Conversas do fluxo do pedido, não do estoque nem da regra de preço: as bronzinas da base real não têm preço
    (ficam fora da busca) nem estoque. Usam a cópia precificada da base e estoque simulado (999); o estoque real e a
    regra de preço são testados em test_fluxo_estoque.py e nos testes da API."""
    return EstoqueSimulado(transporte_api_precificado)

FRONTIER = "bronzina do Frontier 2008"
LISTA_FRONTIER_2008 = ("O motor do seu veículo é um destes da lista?\n"
                       "1. 4.07 TCE SPRINT 2.8 12V L4 SOHC\n2. M9T - 2.3L 16V DOHC L4\n3. SPRINT EURO 3 2.8 L 12V SOHC L4\n"
                       "4. YD25 SELL 2.5L 16V\n5. YD25DDTI / YD25ETI 2.5L 16V DOHC L4\n6. YD25ETI 2.5 16V L4 DOHC")
MARCH = "Preciso de anel de pistão do March 2015."
LISTA_MARCH_2015 = ("O motor do seu veículo é um destes da lista?\n1. D4D HI-POWER 1.0 16V L4 SOHC\n2. D4D 1.0 L 16V DOHC L4\n"
                    "3. HR10 1.0 12V L3 DOHC\n4. HR16DE - 1.6L 16V DOHC L4\n5. HR16 - 1.6L 16V DOHC L4")
SENTRA = "Quero o preço das válvulas do motor do Sentra 2016."
M10_SENTRA = "Veículo encontrado com sucesso: NISSAN SENTRA, 2016, motor CVVTCS 2.0 L 16V DOHC L4, FLEX."


def nao_encontrada(peca: str, veiculo: str) -> list[str]:
    """Fase realizar_pedido: a peça não existe para o veículo (M29) e o chatbot pergunta se quer outra (M28)."""
    return [f"Não encontramos {peca} para {veiculo}.", M["M28"]]


def opcoes(peca: str, itens: list[str]) -> str:
    return "\n".join([f"Encontrei estas opções de {peca} para o seu veículo. Qual delas você deseja?",
                      *(f"{i}. {item}" for i, item in enumerate(itens, start=1))])


M26_SENTRA_BRONZINA = opcoes("bronzina", [
    "BRONZINA BIELA NISSAN 1.8 16V / 2.0 16V MR18DE +0,25 (55.386.107)",
    "BRONZINA BIELA NISSAN 1.8 16V / 2.0 16V MR18DE STD (55.386.007)",
    "BRONZINA MANCAL NISSAN 1.8 16V/2.0 16V +0,25 (55.456.107)",
    "BRONZINA MANCAL NISSAN 1.8 16V/2.0 16V +0,50 (55.456.207)",
    "BRONZINA MANCAL NISSAN 1.8 16V/2.0 16V STD (55.456.007)"])
M6_ANO = "Poderia, por favor, me informar o ano de fabricação?"

ROTEIRO = {
    FRONTIER: interp(veiculos=[veic("Frontier", "2008", pecas=["bronzina"])]),
    MARCH: interp(veiculos=[veic("March", "2015", pecas=["anel de pistão"])]),
    SENTRA: interp(veiculos=[veic("Sentra", "2016", pecas=["válvulas"])]),
    "não sei": interp("nao_sei"),
    "oi": interp("saudacao"),
    "xyz": interp("outra", compreensivel=False),
    "vocês atendem Fiat?": interp("pergunta", perguntas=[perg("fabricante", "Fiat")]),
}


def _roteiro(**extra):
    return {**ROTEIRO, **extra}


def _pendencias(conversa) -> list[str]:
    return conversa.encerrar().read_text(encoding="utf-8-sig").split("=== Pendências da sessão ===\n", 1)[1].splitlines()


def test_escolha_por_numero(nova_conversa, transporte_api):
    conversa = nova_conversa(_roteiro())
    assert conversa.responder(FRONTIER) == [LISTA_FRONTIER_2008]
    chamadas_llm = len(conversa.interpretador_falso.chamadas)
    assert conversa.responder("6") == [
        "Veículo encontrado com sucesso: NISSAN FRONTIER, 2008, motor YD25ETI 2.5 16V L4 DOHC, DIESEL.",
        opcoes("bronzina", ["BRONZINA MANCAL NISSAN 2.5 16V YD25D +0,25 (55.455.107)",
                            "BRONZINA MANCAL NISSAN 2.5 16V YD25D +0,50 (55.455.207)",
                            "BRONZINA MANCAL NISSAN 2.5 16V YD25D STD (55.455.007)"])]
    assert len(conversa.interpretador_falso.chamadas) == chamadas_llm
    pendencias = _pendencias(conversa)
    assert any(p.startswith("[AMBIGUIDADE]") and "escolha do usuário: 6" in p for p in pendencias)
    assert any("ANO_FIM_AUSENTE" in p and "31393" in p for p in pendencias)
    assert any("MOTORIZACAO_COMPOSTA" in p and "36311" in p for p in pendencias)
    conferir_revisao_no_txt(transporte_api, conversa.registro.caminho)


def test_escolha_por_codigo(nova_conversa):
    conversa = nova_conversa(_roteiro())
    assert conversa.responder(MARCH) == [LISTA_MARCH_2015]
    assert conversa.responder("HR16") == [
        "Veículo encontrado com sucesso: NISSAN MARCH, 2015, motor HR16 - 1.6L 16V DOHC L4, FLEX.",
        *nao_encontrada("anel de pistão", "NISSAN MARCH, 2015, motor HR16 - 1.6L 16V DOHC L4, FLEX")]


def test_kicks_2018_m9(nova_conversa, transporte_api):
    texto = "Tem anel de pistão pro Kicks 2018?"
    conversa = nova_conversa(_roteiro(**{texto: interp(veiculos=[veic("Kicks", "2018", pecas=["anel de pistão"])])}))
    assert conversa.responder(texto) == ["O combustível do seu veículo é um destes da lista?\n1. FLEX\n2. GASOLINA"]
    assert conversa.responder("1") == [
        "Veículo encontrado com sucesso: NISSAN KICKS, 2018, motor HR16DE 1.6 16V L4 DOHC, FLEX.",
        *nao_encontrada("anel de pistão", "NISSAN KICKS, 2018, motor HR16DE 1.6 16V L4 DOHC, FLEX")]
    assert any("COMBUSTIVEL_CONFLITANTE" in p for p in _pendencias(conversa))
    conferir_revisao_no_txt(transporte_api, conversa.registro.caminho)


def test_nao_sei_m20_e_lista_aberta(nova_conversa):
    # depois da M20 a mensagem é interpretada primeiro (um pedido novo não pode ser capturado pela lista aberta)
    conversa = nova_conversa(_roteiro(**{"1.6": interp("outra", veiculos=[veic(motorizacao="1.6")])}))
    conversa.responder(MARCH)
    assert conversa.responder("não sei") == [M["M20"]]
    assert conversa.responder("1.6") == [
        "O motor do seu veículo é um destes da lista?\n1. HR16DE - 1.6L 16V DOHC L4\n2. HR16 - 1.6L 16V DOHC L4"]
    assert any(p.startswith("[AMBIGUIDADE]") and "não resolvida" in p for p in _pendencias(conversa))


def test_tres_invalidas_m20(nova_conversa):
    conversa = nova_conversa(_roteiro())
    conversa.responder(FRONTIER)
    assert conversa.responder("vocês atendem Fiat?") == [LISTA_FRONTIER_2008]
    assert conversa.responder("oi") == [LISTA_FRONTIER_2008]
    assert conversa.responder("xyz") == [M["M20"]]


def test_correcao_refaz_busca(nova_conversa, transporte_api):
    texto = "na verdade é 2016"
    conversa = nova_conversa(_roteiro(**{texto: interp("correcao", veiculos=[veic(ano="2016")])}))
    conversa.responder(FRONTIER)
    respostas = conversa.responder(texto)
    assert ("/v1/veiculos/motorizacoes", {"modelo": "FRONTIER", "ano": 2016}) in transporte_api.chamadas
    assert respostas and respostas != [M["M22"]] and respostas != [LISTA_FRONTIER_2008]


def test_coleta_nao_sei_m24(nova_conversa):
    texto = "bronzina do March"
    conversa = nova_conversa(_roteiro(**{texto: interp(veiculos=[veic("March", pecas=["bronzina"])])}))
    assert conversa.responder(texto) == [M6_ANO]
    assert conversa.responder("não sei") == [M["M24"]]
    assert any(p.startswith("[DADO AUSENTE] o ano de fabricação") for p in _pendencias(conversa))


def test_coleta_tres_invalidas_m24(nova_conversa):
    texto = "bronzina do March"
    conversa = nova_conversa(_roteiro(**{texto: interp(veiculos=[veic("March", pecas=["bronzina"])])}))
    assert conversa.responder(texto) == [M6_ANO]
    assert conversa.responder("oi") == [M6_ANO]
    assert conversa.responder("vocês atendem Fiat?") == [M6_ANO]
    assert conversa.responder("xyz") == [M["M24"]]


def test_reaproveita_peca_nova(nova_conversa, transporte_api):
    texto = "e o pistão?"
    conversa = nova_conversa(_roteiro(**{texto: interp(pecas_gerais=["pistão"])}))
    assert conversa.responder(SENTRA)[0] == M10_SENTRA
    buscas = sum(1 for caminho, _ in transporte_api.chamadas if caminho == "/v1/veiculos/motorizacoes")
    sentra = "NISSAN SENTRA, 2016, motor CVVTCS 2.0 L 16V DOHC L4, FLEX"
    assert conversa.responder(texto) == nao_encontrada("pistão", sentra)
    assert sum(1 for caminho, _ in transporte_api.chamadas if caminho == "/v1/veiculos/motorizacoes") == buscas
    assert f"[PEÇA NÃO ENCONTRADA] pistão: {sentra}" in _pendencias(conversa)


def test_modelo_novo_pede_ano(nova_conversa):
    texto = "e para o Kicks?"
    conversa = nova_conversa(_roteiro(**{texto: interp(veiculos=[veic("Kicks")])}))
    conversa.responder(SENTRA)
    assert conversa.responder(texto) == [M6_ANO]


DOIS = "bronzina para o March 2015 e para o Sentra 2016"
ROTEIRO_DOIS = {DOIS: interp(veiculos=[veic("March", "2015", pecas=["bronzina"]), veic("Sentra", "2016", pecas=["bronzina"])])}
M18_DOIS = "Recebi pedidos para mais de um veículo. Por qual deles começamos?\n1. MARCH, 2015\n2. SENTRA, 2016"
M10_SENTRA_BRONZINA = [M10_SENTRA, M26_SENTRA_BRONZINA]


def test_dois_veiculos_m18_m19(nova_conversa):
    conversa = nova_conversa(_roteiro(**ROTEIRO_DOIS))
    assert conversa.responder(DOIS) == [M18_DOIS]
    assert conversa.responder("2") == M10_SENTRA_BRONZINA
    assert conversa.responder("nenhuma") == ["A peça bronzina não entrou no pedido.", M["M28"]]
    # a M19 vem quando o cliente encerra as peças do veículo atual
    assert conversa.responder("não") == ["Vamos agora ao próximo veículo: MARCH, 2015.", LISTA_MARCH_2015]


def test_m20_com_veiculo_pendente_m19(nova_conversa):
    conversa = nova_conversa(_roteiro(**ROTEIRO_DOIS))
    conversa.responder(DOIS)
    assert conversa.responder("1") == [LISTA_MARCH_2015]
    assert conversa.responder("não sei") == [M["M20"], "Vamos agora ao próximo veículo: SENTRA, 2016.",
                                             *M10_SENTRA_BRONZINA]


def test_m22_mantem_estado(nova_conversa):
    texto = "o primeiro talvez"
    conversa = nova_conversa(_roteiro(**{texto: FalhaTecnica("falha simulada do Gemini")}))
    conversa.responder(MARCH)
    assert conversa.responder(texto) == [M["M22"]]
    assert conversa.responder("3") == [
        "Veículo encontrado com sucesso: NISSAN MARCH, 2015, motor HR10 1.0 12V L3 DOHC, FLEX.",
        *nao_encontrada("anel de pistão", "NISSAN MARCH, 2015, motor HR10 1.0 12V L3 DOHC, FLEX")]
