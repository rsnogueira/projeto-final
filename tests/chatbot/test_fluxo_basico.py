"""Conversa até a primeira resposta (sem tratar as respostas às listas): cenários da Validação 5 e da skill.

API real em processo (base em modo leitura) e interpretador falso; cada teste confere as mensagens exatas e,
ao encerrar, que todo alerta de revisão das respostas usadas está no TXT.
"""

import pytest
from apoio_chatbot import conferir_revisao_no_txt, interp, perg, veic

from chatbot_vendas.erros import FalhaTecnica
from chatbot_vendas.mensagens import MENSAGENS as M

pytestmark = pytest.mark.base_real

LISTA_FRONTIER_2008 = ("O motor do seu veículo é um destes da lista?\n"
                       "1. 4.07 TCE SPRINT 2.8 12V L4 SOHC\n2. M9T - 2.3L 16V DOHC L4\n3. SPRINT EURO 3 2.8 L 12V SOHC L4\n"
                       "4. YD25 SELL 2.5L 16V\n5. YD25DDTI / YD25ETI 2.5L 16V DOHC L4\n6. YD25ETI 2.5 16V L4 DOHC")
M10_SENTRA = "Veículo encontrado com sucesso: NISSAN SENTRA, 2016, motor CVVTCS 2.0 L 16V DOHC L4, FLEX."
VEICULO_SENTRA = "NISSAN SENTRA, 2016, motor CVVTCS 2.0 L 16V DOHC L4, FLEX"
# fase realizar_pedido: a base não tem válvulas para o Sentra 2016 (só bronzinas), então vem a M29 e a M28
APOS_M10_VALVULAS = [f"Não encontramos válvulas para {VEICULO_SENTRA}.", M["M28"]]


def _pendencias(conversa) -> list[str]:
    texto = conversa.encerrar().read_text(encoding="utf-8-sig")
    return texto.split("=== Pendências da sessão ===\n", 1)[1].splitlines()


def test_abertura_e_identificacao(nova_conversa):
    conversa = nova_conversa({}, identificar=False)
    assert conversa.iniciar() == [M["M1"], M["M2"]]
    assert conversa.responder("Ana Exemplo, (11) 90000-0000") == [M["M3"]]
    assert conversa.interpretador_falso.chamadas == []
    linhas = conversa.encerrar().read_text(encoding="utf-8-sig").splitlines()
    assert linhas[:4] == [f"[10:00:00] Chatbot: {M['M1']}", f"[10:00:00] Chatbot: {M['M2']}",
                          "[10:00:00] Usuário: Ana Exemplo, (11) 90000-0000", f"[10:00:00] Chatbot: {M['M3']}"]


def test_identificacao_incompleta(nova_conversa):
    conversa = nova_conversa({}, identificar=False)
    conversa.iniciar()
    assert conversa.responder("Ana") == ["Poderia, por favor, me informar o seu telefone?"]
    assert conversa.responder("Ana 1234") == [M["M21"]]
    assert conversa.responder("11 90000-0000") == [M["M3"]]
    assert conversa.interpretador_falso.chamadas == []


def test_nao_compreendida(nova_conversa):
    conversa = nova_conversa({"asdf qwer": interp("outra", compreensivel=False)})
    assert conversa.responder("asdf qwer") == [M["M4"]]


def test_fora_do_tema(nova_conversa):
    conversa = nova_conversa({"vai chover amanhã?": interp("fora_do_tema")})
    assert conversa.responder("vai chover amanhã?") == [M["M5"]]


def test_saudacao(nova_conversa):
    conversa = nova_conversa({"oi": interp("saudacao")})
    assert conversa.responder("oi") == [M["M3"]]


def test_mensagem_vazia_m4_sem_llm(nova_conversa):
    conversa = nova_conversa({})
    assert conversa.responder("   ") == [M["M4"]]
    assert conversa.interpretador_falso.chamadas == []


def test_pedido_sem_dados_pede_os_tres(nova_conversa):
    conversa = nova_conversa({"quero orçamento": interp("pedido")})
    assert conversa.responder("quero orçamento") == [
        "Poderia, por favor, me informar o modelo do veículo, o ano de fabricação e a peça desejada?"]


def test_falta_ano(nova_conversa):
    texto = "Vocês têm bronzina para o March?"
    conversa = nova_conversa({texto: interp(veiculos=[veic("March", pecas=["bronzina"])])})
    assert conversa.responder(texto) == ["Poderia, por favor, me informar o ano de fabricação?"]


def test_ano_dois_digitos_m23(nova_conversa):
    texto = "bronzina do Frontier 08"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Frontier", "08", pecas=["bronzina"])])})
    assert conversa.responder(texto) == [M["M23"]]


def test_conferencia_descarta_modelo_corrigido(nova_conversa):
    texto = "bronzina do Fronter 2008"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Frontier", "2008", pecas=["bronzina"])])})
    assert conversa.responder(texto) == ["Poderia, por favor, me informar o modelo do veículo?"]


def test_nao_encontrado(nova_conversa, transporte_api):
    texto = "Quero um carburador para Rural Willys, ano 2000."
    conversa = nova_conversa({texto: interp(veiculos=[veic("Rural Willys", "2000", pecas=["carburador"])])})
    assert conversa.responder(texto) == [
        "Não encontramos este veículo na base RURAL WILLYS, 2000; certifique-se de que os dados estão corretos."]
    pendencias = _pendencias(conversa)
    assert any(p.startswith("[INFORMATIVA]") and "MODELO_NAO_ENCONTRADO" in p for p in pendencias)


def test_encontrado_sentra_2016(nova_conversa, transporte_api):
    texto = "Quero o preço das válvulas do motor do Sentra 2016."
    conversa = nova_conversa({texto: interp(veiculos=[veic("Sentra", "2016", pecas=["válvulas"])])})
    assert conversa.responder(texto) == [M10_SENTRA, *APOS_M10_VALVULAS]
    assert ("/v1/veiculos/pecas", {"codigos_aplicacao": [34568, 34569, 34570]}) in transporte_api.chamadas
    assert f"[PEÇA NÃO ENCONTRADA] válvulas: {VEICULO_SENTRA}" in _pendencias(conversa)


def test_motor_incompativel_um_candidato(nova_conversa):
    texto = "Preciso de válvulas para o Sentra 2016 1.8."
    conversa = nova_conversa({texto: interp(veiculos=[veic("Sentra", "2016", "1.8", pecas=["válvulas"])])})
    assert conversa.responder(texto) == [
        "Não encontramos este veículo na base SENTRA, 2016, motor 1.8; certifique-se de que os dados estão corretos."]


def test_p17_livina_2013(nova_conversa, transporte_api):
    texto = "Preciso de bronzina para o Livina 2013."
    conversa = nova_conversa({texto: interp(veiculos=[veic("Livina", "2013", pecas=["bronzina"])])})
    assert conversa.responder(texto) == [
        "Veículo encontrado com sucesso: NISSAN LIVINA, 2013, motor MR18DE 1.8 16V L4 DOHC, FLEX.",
        "Não encontramos bronzina para NISSAN LIVINA, 2013, motor MR18DE 1.8 16V L4 DOHC, FLEX.",
        M["M28"],
    ]
    pendencias = _pendencias(conversa)
    for aplicacao in ("15569", "34564"):
        assert any("CORRESPONDENCIA_PARCIAL_MODELO" in p and aplicacao in p for p in pendencias)
    conferir_revisao_no_txt(transporte_api, conversa.registro.caminho)


def test_fabricante_separado_do_modelo(nova_conversa, transporte_api):
    texto = "bronzina do Nissan Frontier 2008"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Nissan Frontier", "2008", pecas=["bronzina"])])})
    assert conversa.responder(texto) == [LISTA_FRONTIER_2008]
    assert ("/v1/veiculos/motorizacoes", {"modelo": "FRONTIER", "ano": 2008, "fabricante": "NISSAN"}) in (
        transporte_api.chamadas)


def test_yd25_filtra_lista(nova_conversa):
    texto = "bronzina do Frontier 2008 com motor YD25"
    conversa = nova_conversa({texto: interp(veiculos=[veic("Frontier", "2008", "YD25", pecas=["bronzina"])])})
    assert conversa.responder(texto) == ["O motor do seu veículo é um destes da lista?\n1. YD25 SELL 2.5L 16V\n"
                                         "2. YD25DDTI / YD25ETI 2.5L 16V DOHC L4\n3. YD25ETI 2.5 16V L4 DOHC"]


def test_perguntas_aceitaveis(nova_conversa):
    conversa = nova_conversa({
        "Vocês trabalham com peças da Riosulense?": interp("pergunta", perguntas=[perg("fornecedor", "Riosulense")]),
        "E com peças para carros da Fiat?": interp("pergunta", perguntas=[perg("fabricante", "Fiat")]),
        "Vocês trabalham com peças da Nissan?": interp("pergunta", perguntas=[perg("fabricante_ou_fornecedor", "Nissan")]),
        "Que tipo de pergunta você atende?": interp("pergunta", perguntas=[perg("tipo_de_pergunta")]),
    })
    assert conversa.responder("Vocês trabalham com peças da Riosulense?") == [
        "Sim. Hoje trabalhamos somente com peças do fornecedor Riosulense."]
    assert conversa.responder("E com peças para carros da Fiat?") == ["Não atendemos veículos FIAT no momento."]
    assert conversa.responder("Vocês trabalham com peças da Nissan?") == ["Sim, atendemos veículos NISSAN."]
    assert conversa.responder("Que tipo de pergunta você atende?") == [M["M12"]]


def test_fornecedor_desconhecido(nova_conversa):
    texto = "trabalham com peças da Mahle?"
    conversa = nova_conversa({texto: interp("pergunta", perguntas=[perg("fabricante_ou_fornecedor", "Mahle")])})
    assert conversa.responder(texto) == ["Não. Hoje trabalhamos somente com peças do fornecedor Riosulense."]


def test_pergunta_de_modelo(nova_conversa):
    conversa = nova_conversa({
        "atendem o March?": interp("pergunta", perguntas=[perg("modelo", "March")]),
        "atendem o Troller?": interp("pergunta", perguntas=[perg("modelo", "Troller")]),
    })
    assert conversa.responder("atendem o March?") == ["Sim, o modelo MARCH consta na nossa base."]
    assert conversa.responder("atendem o Troller?") == ["Não encontramos o modelo TROLLER na nossa base."]


def test_pergunta_e_pedido_juntos(nova_conversa):
    texto = "Vocês atendem Nissan? Preciso de válvulas do Sentra 2016"
    conversa = nova_conversa({texto: interp(perguntas=[perg("fabricante_ou_fornecedor", "Nissan")],
                                            veiculos=[veic("Sentra", "2016", pecas=["válvulas"])])})
    assert conversa.responder(texto) == ["Sim, atendemos veículos NISSAN.", M10_SENTRA, *APOS_M10_VALVULAS]


def test_mascaramento(nova_conversa):
    mascarado = "sou a [NOME], preciso de bronzina do Frontier 2008"
    conversa = nova_conversa({mascarado: interp(veiculos=[veic("Frontier", "2008", pecas=["bronzina"])])})
    assert conversa.responder("sou a Ana Exemplo, preciso de bronzina do Frontier 2008") == [LISTA_FRONTIER_2008]
    textos_e_contextos = " ".join(t + c for t, c in conversa.interpretador_falso.chamadas)
    assert "Ana" not in textos_e_contextos and "90000" not in textos_e_contextos


def test_falha_tecnica_m22(nova_conversa, transporte_falho):
    conversa = nova_conversa({
        "bronzina do Frontier 2008": interp(veiculos=[veic("Frontier", "2008", pecas=["bronzina"])]),
        "oi": interp("saudacao"),
    }, transporte=transporte_falho)
    assert conversa.responder("bronzina do Frontier 2008") == [M["M22"]]
    assert conversa.responder("oi") == [M["M3"]]
    assert any(p.startswith("[FALHA]") for p in _pendencias(conversa))


def test_confirmador_so_gera_pendencia(nova_conversa):
    class Confirmador:
        def confirmar(self, veiculo):
            return [("FIPE", "divergência de teste")]

    texto = "Quero o preço das válvulas do motor do Sentra 2016."
    conversa = nova_conversa({texto: interp(veiculos=[veic("Sentra", "2016", pecas=["válvulas"])])},
                             confirmador=Confirmador())
    assert conversa.responder(texto) == [M10_SENTRA, *APOS_M10_VALVULAS]
    assert "[FIPE] divergência de teste" in _pendencias(conversa)
