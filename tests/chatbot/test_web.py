"""Página web (Gradio): as funções da página sobre a base real (API em processo, LLM simulada), sem navegador."""

import os

import gradio as gr
import pytest
from apoio_chatbot import IDENTIFICACAO, InterpretadorFalso, interp, veic

from chatbot_vendas import web
from chatbot_vendas.erros import ConfiguracaoInvalida, FalhaTecnica
from chatbot_vendas.mensagens import MENSAGENS as M
from chatbot_vendas.partida import preparar

pytestmark = pytest.mark.base_real

FRONTIER = "bronzina do Frontier 2008"


def _bot(*mensagens: str) -> list[dict]:
    return [{"role": "assistant", "content": m} for m in mensagens]


def _fabrica(tmp_path, transporte_api, roteiro=None):
    roteiro = roteiro or {FRONTIER: interp(veiculos=[veic("Frontier", "2008", pecas=["bronzina"])])}
    _config, fabrica = preparar({"GEMINI_API_KEY": "x", "CHATBOT_SAIDA": str(tmp_path)}, transporte=transporte_api,
                                interpretador=InterpretadorFalso(roteiro))
    return fabrica


def _txts(tmp_path) -> list[str]:
    return [p.read_text(encoding="utf-8-sig") for p in sorted(tmp_path.glob("*_chat_*.txt"))]


def test_abrir_mostra_as_boas_vindas(tmp_path, transporte_api):
    _conversa, historico = web.abrir(_fabrica(tmp_path, transporte_api))
    assert historico == _bot(M["M1"], M["M2"])


def test_conversa_com_historico_de_usuario_e_chatbot(tmp_path, transporte_api):
    conversa, historico = web.abrir(_fabrica(tmp_path, transporte_api))
    caixa, historico, conversa = web.enviar(IDENTIFICACAO, historico, conversa)
    assert caixa == "" and historico[-2:] == [{"role": "user", "content": IDENTIFICACAO}, *_bot(M["M3"])]
    _caixa, historico, conversa = web.enviar(FRONTIER, historico, conversa)
    assert historico[-2] == {"role": "user", "content": FRONTIER}
    assert historico[-1]["role"] == "assistant" and historico[-1]["content"].startswith(M["M8"] + "\n1. ")


def test_texto_vazio_nao_envia(tmp_path, transporte_api):
    conversa, historico = web.abrir(_fabrica(tmp_path, transporte_api))
    assert web.enviar("   ", historico, conversa) == ("", historico, conversa)


def test_sair_encerra_grava_o_txt_e_mostra_a_m43(tmp_path, transporte_api):
    conversa, historico = web.abrir(_fabrica(tmp_path, transporte_api))
    _caixa, historico, conversa = web.enviar(IDENTIFICACAO, historico, conversa)
    _caixa, historico, conversa = web.enviar("sair", historico, conversa)
    assert conversa is None and historico[-1] == _bot(M["M43"])[0]
    [txt] = _txts(tmp_path)
    assert "=== Pendências da sessão ===" in txt and "Usuário: sair" not in txt


def test_botao_encerrar(tmp_path, transporte_api):
    conversa, historico = web.abrir(_fabrica(tmp_path, transporte_api))
    historico, conversa = web.encerrar(historico, conversa)
    assert conversa is None and historico == _bot(M["M1"], M["M2"], M["M43"])
    assert web.encerrar(historico, None) == (historico, None)  # segundo clique: nada muda
    assert len(_txts(tmp_path)) == 1


def test_envio_depois_de_encerrar_nao_faz_nada(tmp_path, transporte_api):
    historico = _bot(M["M43"])
    assert web.enviar("oi", historico, None) == ("", historico, None)


def test_aba_fechada_ou_inativa_grava_o_txt(tmp_path, transporte_api):
    conversa, _historico = web.abrir(_fabrica(tmp_path, transporte_api))
    web.encerrar_ao_sair(conversa)
    web.encerrar_ao_sair(None)  # conversa já encerrada pelo botão
    [txt] = _txts(tmp_path)
    assert "=== Pendências da sessão ===" in txt


def test_falha_tecnica_aparece_como_m22_e_a_conversa_continua(tmp_path, transporte_api):
    fabrica = _fabrica(tmp_path, transporte_api, {FRONTIER: FalhaTecnica("falha simulada do Gemini")})
    conversa, historico = web.abrir(fabrica)
    _caixa, historico, conversa = web.enviar(IDENTIFICACAO, historico, conversa)
    _caixa, historico, conversa = web.enviar(FRONTIER, historico, conversa)
    assert historico[-1] == _bot(M["M22"])[0] and conversa is not None


def test_interface_no_estilo_whatsapp(tmp_path, transporte_api):
    demo = web.criar_interface(_fabrica(tmp_path, transporte_api))
    componentes = list(demo.blocks.values())
    [chatbot] = [c for c in componentes if isinstance(c, gr.Chatbot)]
    assert chatbot.render_markdown is False and chatbot.sanitize_html is True
    [caixa] = [c for c in componentes if isinstance(c, gr.Textbox)]
    assert caixa.placeholder == "Digite uma mensagem"
    assert {"Enviar", "Encerrar conversa"} <= {c.value for c in componentes if isinstance(c, gr.Button)}
    [estado] = [c for c in componentes if isinstance(c, gr.State)]
    assert estado.time_to_live == 30 * 60 and estado.delete_callback is web.encerrar_ao_sair
    assert demo.analytics_enabled is False and os.environ.get("GRADIO_ANALYTICS_ENABLED") == "False"


def test_lancamento_so_neste_computador():
    parametros = web.parametros_de_lancamento({})
    assert (parametros["server_name"], parametros["server_port"], parametros["share"]) == ("127.0.0.1", 7860, False)
    assert web.parametros_de_lancamento({"CHATBOT_WEB_PORTA": "7999"})["server_port"] == 7999


@pytest.mark.parametrize("porta", ["abc", "0", "70000"])
def test_porta_invalida(porta):
    with pytest.raises(ConfiguracaoInvalida):
        web.parametros_de_lancamento({"CHATBOT_WEB_PORTA": porta})
