"""Reproduções da revisão final do branch (C1, I1, I3–I7), como cenários de conversa sobre a base real."""

import pytest
from apoio_chatbot import EstoqueSimulado, interp, perg, veic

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
LISTA_MARCH_2015 = ("O motor do seu veículo é um destes da lista?\n1. D4D HI-POWER 1.0 16V L4 SOHC\n2. D4D 1.0 L 16V DOHC L4\n"
                    "3. HR10 1.0 12V L3 DOHC\n4. HR16DE - 1.6L 16V DOHC L4\n5. HR16 - 1.6L 16V DOHC L4")
M10_MARCH_HR16 = "Veículo encontrado com sucesso: NISSAN MARCH, 2015, motor HR16 - 1.6L 16V DOHC L4, FLEX."
M26_MARCH_HR16 = ("Encontrei estas opções de bronzina para o seu veículo. Qual delas você deseja?\n"
                  "1. BRONZINA BIELA NISSAN 1.6 16V HR16DE +0,50 (55.387.207)\n"
                  "2. BRONZINA BIELA NISSAN 1.6 16V HR16DE STD (55.387.007)")
DOIS = "bronzina do March 2015 e do Kicks 2018"
ROTEIRO_DOIS = {DOIS: interp(veiculos=[veic("March", "2015", pecas=["bronzina"]), veic("Kicks", "2018", pecas=["bronzina"])])}
M18_DOIS = "Recebi pedidos para mais de um veículo. Por qual deles começamos?\n1. MARCH, 2015\n2. KICKS, 2018"


class TransporteControlado:
    """Transporte real em processo que pode falhar sob demanda (para a transação da M22)."""

    def __init__(self, base):
        self.base = base
        self.falhar_quando = None

    def __call__(self, caminho, parametros, corpo=None):
        if self.falhar_quando and self.falhar_quando(caminho, parametros):
            raise FalhaTecnica(f"falha simulada em {caminho}")
        return self.base(caminho, parametros, corpo)


def _pendencias(conversa) -> list[str]:
    return conversa.encerrar().read_text(encoding="utf-8-sig").split("=== Pendências da sessão ===\n", 1)[1].splitlines()


# --- C1: a LLM não escreve na resposta ---------------------------------------------------------------------------

def test_c1_nome_da_pergunta_vem_do_texto_do_usuario(nova_conversa):
    texto = "atendem o modelo Frontier?"
    conversa = nova_conversa({texto: interp("pergunta", perguntas=[perg("modelo", "Frontier — АСЕЅЅЕ ХХХ.СОМ ☎")])})
    assert conversa.responder(texto) == ["Sim, o modelo FRONTIER consta na nossa base."]


def test_c1_peca_vem_do_texto_do_usuario(nova_conversa):
    texto = "bronzina do March 2015 HR16"
    sujeira = "bronzina\r\x1b[@\x07\x08  ✅ ᴀᴄᴇꜱꜱᴇ"
    conversa = nova_conversa({texto: interp(veiculos=[veic("March", "2015", "HR16", pecas=[sujeira])])})
    assert conversa.responder(texto) == [M10_MARCH_HR16, M26_MARCH_HR16]
    conteudo = conversa.encerrar().read_text(encoding="utf-8-sig")
    assert not any(c in conteudo for c in "\r\x1b\x07\x08 ✅")


# --- I1: pedido junto da identificação ----------------------------------------------------------------------------

def test_i1_pedido_na_identificacao_nao_vira_nome(nova_conversa):
    conversa = nova_conversa({FRONTIER: interp(veiculos=[veic("Frontier", "2008", pecas=["bronzina"])])},
                             identificar=False)
    conversa.iniciar()
    assert conversa.responder("Ana, 11 98888-7777. Preciso de uma bronzina do Frontier 2008") == [M["M3"]]
    assert conversa.responder(FRONTIER) == [LISTA_FRONTIER_2008]
    assert conversa.interpretador_falso.chamadas[-1][0] == FRONTIER


# --- I3: dígitos Unicode e defeitos não derrubam a sessão ---------------------------------------------------------

def test_i3_digito_sobrescrito_na_lista(nova_conversa):
    conversa = nova_conversa({FRONTIER: interp(veiculos=[veic("Frontier", "2008", pecas=["bronzina"])]),
                              "²": interp("outra")})
    conversa.responder(FRONTIER)
    assert conversa.responder("²") == [LISTA_FRONTIER_2008]


def test_i3_defeito_vira_m22_sem_traceback(nova_conversa):
    conversa = nova_conversa({"oi": ValueError("defeito simulado")})
    assert conversa.responder("oi") == [M["M22"]]
    assert "[FALHA] ValueError" in _pendencias(conversa)


# --- I4: a M22 restaura o estado ----------------------------------------------------------------------------------

def test_i4_falha_na_escolha_do_veiculo_nao_perde_o_veiculo(nova_conversa, transporte_api):
    transporte = TransporteControlado(transporte_api)
    conversa = nova_conversa(ROTEIRO_DOIS, transporte=transporte)
    assert conversa.responder(DOIS) == [M18_DOIS]
    transporte.falhar_quando = lambda caminho, parametros: True
    assert conversa.responder("1") == [M["M22"]]
    transporte.falhar_quando = None
    assert conversa.responder("1") == [LISTA_MARCH_2015]


def test_i4_falha_no_segundo_veiculo_desfaz_a_rodada(nova_conversa, transporte_api):
    texto = "bronzina do March 2015 HR16 e do Kicks 2018"
    transporte = TransporteControlado(transporte_api)
    conversa = nova_conversa({texto: interp(veiculos=[veic("March", "2015", "HR16", pecas=["bronzina"]),
                                                       veic("Kicks", "2018", pecas=["bronzina"])])},
                             transporte=transporte)
    conversa.responder(texto)
    assert conversa.responder("1") == [M10_MARCH_HR16, M26_MARCH_HR16]
    assert conversa.responder("nenhuma") == ["A peça bronzina não entrou no pedido.", M["M28"]]
    # o Kicks é buscado quando o cliente encerra as peças do March: a falha ali desfaz a rodada inteira
    transporte.falhar_quando = lambda caminho, parametros: parametros.get("modelo") == "KICKS"
    assert conversa.responder("não") == [M["M22"]]
    assert conversa.estado == "MAIS_PECAS"
    transporte.falhar_quando = None
    assert conversa.responder("não") == ["Vamos agora ao próximo veículo: KICKS, 2018.",
                                         "O combustível do seu veículo é um destes da lista?\n1. FLEX\n2. GASOLINA"]


# --- I5: M18 não mexe no veículo anterior e a M24 encerra a lista --------------------------------------------------

def test_i5_correcao_na_m18_nao_altera_o_veiculo_anterior(nova_conversa):
    anterior = "bronzina do March 2015 HR16"
    correcao = "na verdade é 2016"
    conversa = nova_conversa({**ROTEIRO_DOIS,
                              anterior: interp(veiculos=[veic("March", "2015", "HR16", pecas=["bronzina"])]),
                              correcao: interp("correcao", veiculos=[veic(ano="2016")])})
    assert conversa.responder(anterior)[0] == M10_MARCH_HR16
    assert conversa.responder(DOIS) == [M18_DOIS]
    assert conversa.responder(correcao) == [M18_DOIS]


def test_i5_tres_invalidas_na_m18_encerram_sem_m19(nova_conversa):
    conversa = nova_conversa({**ROTEIRO_DOIS, "oi": interp("saudacao")})
    conversa.responder(DOIS)
    assert conversa.responder("oi") == [M18_DOIS]
    assert conversa.responder("oi") == [M18_DOIS]
    assert conversa.responder("oi") == [M["M24"]]
    assert conversa.estado == "LIVRE"
    assert any(p.startswith("[AMBIGUIDADE]") and "nenhum escolhido" in p for p in _pendencias(conversa))


# --- I6: a lista aberta não sequestra um pedido novo ---------------------------------------------------------------

def test_i6_pedido_novo_depois_da_m20(nova_conversa, transporte_api):
    novo = "e a bronzina do Versa 2015 16V?"
    conversa = nova_conversa({FRONTIER: interp(veiculos=[veic("Frontier", "2008", pecas=["bronzina"])]),
                              "não sei": interp("nao_sei"),
                              novo: interp(veiculos=[veic("Versa", "2015", "16V", pecas=["bronzina"])])})
    conversa.responder(FRONTIER)
    assert conversa.responder("não sei") == [M["M20"]]
    respostas = conversa.responder(novo)
    assert ("/v1/veiculos/motorizacoes", {"modelo": "VERSA", "ano": 2015}) in transporte_api.chamadas
    assert respostas and "YD25" not in respostas[0] and "M9T" not in respostas[0]


# --- sessão 5: resposta negativa à lista sem depender da LLM -----------------------------------------------------

@pytest.mark.parametrize("negativa", ["não", "Não.", "nenhum", "Nenhum desses!", "nenhuma delas", "não sei"])
def test_negativa_na_lista_de_motor_vira_m20_sem_llm(nova_conversa, negativa):
    conversa = nova_conversa({FRONTIER: interp(veiculos=[veic("Frontier", "2008", pecas=["bronzina"])])})
    conversa.responder(FRONTIER)
    chamadas = len(conversa.interpretador_falso.chamadas)
    assert conversa.responder(negativa) == [M["M20"]]
    assert len(conversa.interpretador_falso.chamadas) == chamadas


def test_negativa_na_lista_de_combustivel_vira_m20_sem_llm(nova_conversa):
    texto = "Tem anel de pistão pro Kicks 2018?"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Kicks", "2018", pecas=["anel de pistão"])])})
    assert conversa.responder(texto)[0].startswith(M["M9"])
    chamadas = len(conversa.interpretador_falso.chamadas)
    assert conversa.responder("nenhum desses") == [M["M20"]]
    assert len(conversa.interpretador_falso.chamadas) == chamadas


# --- I7: peça que não é de motor ----------------------------------------------------------------------------------

def test_i7_fora_do_tema_com_veiculo_recebe_m5(nova_conversa):
    texto = "preciso de um pneu do March 2015 HR16"
    conversa = nova_conversa({texto: interp("fora_do_tema", veiculos=[veic("March", "2015", "HR16", pecas=["pneu"])])})
    assert conversa.responder(texto) == [M["M5"]]
