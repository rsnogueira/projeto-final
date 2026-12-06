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


# --- revisão final do branch: reproduções ------------------------------------------------------------------------

import threading  # noqa: E402
import time  # noqa: E402


def test_parar_o_servidor_grava_os_txt_das_conversas_abertas(tmp_path, transporte_api, monkeypatch):
    """C1: Ctrl+C no servidor não pode deixar TXT sem a seção de pendências."""
    fabrica = _fabrica(tmp_path, transporte_api)

    class PaginaFalsa:
        def queue(self):
            return self

        def launch(self, **_parametros):
            sessao, historico = web.abrir(fabrica, "aba-c1")
            web.enviar(IDENTIFICACAO, historico, sessao)
            raise KeyboardInterrupt

    monkeypatch.setattr(web, "preparar", lambda ambiente: (None, fabrica))
    monkeypatch.setattr(web, "criar_interface", lambda fabrica: PaginaFalsa())
    assert web.main({"CHATBOT_WEB_PORTA": "7999"}) == 0
    [txt] = _txts(tmp_path)
    assert "=== Pendências da sessão ===" in txt


def test_main_sem_ambiente_explicito_le_o_env(tmp_path, monkeypatch):
    """Chamado como `python -m chatbot_vendas.web`: o ambiente recebido inclui as variáveis do .env."""
    from chatbot_vendas import config

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    arquivo = tmp_path / ".env"
    arquivo.write_text("GEMINI_API_KEY=do-arquivo\n", encoding="utf-8")
    monkeypatch.setattr(config, "ARQUIVO_ENV", arquivo)
    recebidos = []

    def preparar_falso(ambiente):
        recebidos.append(dict(ambiente))
        raise ConfiguracaoInvalida("parar aqui")

    monkeypatch.setattr(web, "preparar", preparar_falso)
    assert web.main() == 1
    assert recebidos[0]["GEMINI_API_KEY"] == "do-arquivo"


def test_fechar_a_aba_encerra_na_hora(tmp_path, transporte_api):
    """I1: o Gradio só apaga o estado da aba fechada 1 hora depois; o unload encerra na hora."""
    web.abrir(_fabrica(tmp_path, transporte_api), "aba-i1")
    web.ABAS.fechar("aba-i1")
    web.ABAS.fechar("aba-que-nao-existe")
    [txt] = _txts(tmp_path)
    assert "=== Pendências da sessão ===" in txt
    demo = web.criar_interface(_fabrica(tmp_path, transporte_api))
    assert any(alvo[1] == "unload" for dep in demo.fns.values() for alvo in dep.targets)


def test_mensagem_depois_de_expirar_mostra_a_m43(tmp_path, transporte_api):
    """I2: sessão expirada por inatividade: a próxima mensagem recebe a M43, em vez de sumir."""
    historico = _bot(M["M1"], M["M2"], M["M3"])
    _caixa, historico, sessao = web.enviar("oi", historico, None)
    assert sessao is None and historico[-2:] == [{"role": "user", "content": "oi"}, *_bot(M["M43"])]


def test_m43_nao_se_repete_com_o_historico_que_o_gradio_devolve():
    """Na página, o histórico volta normalizado (content em lista de partes): a M43 continua aparecendo uma vez só."""
    chatbot = gr.Chatbot()
    historico = chatbot.preprocess(chatbot.postprocess(_bot(M["M1"], M["M43"])))
    assert isinstance(historico[-1]["content"], list)  # o formato real, e não o texto puro
    assert web.enviar("oi", historico, None) == ("", historico, None)


def test_caixa_e_botoes_so_ativos_depois_de_abrir(tmp_path, transporte_api):
    """I2: antes do load, enviar não teria conversa: a caixa e os botões começam desativados."""
    componentes = list(web.criar_interface(_fabrica(tmp_path, transporte_api)).blocks.values())
    assert all(c.interactive is False for c in componentes if isinstance(c, (gr.Textbox, gr.Button)))


class _InterpretadorLento(InterpretadorFalso):
    def __init__(self, roteiro, entrou: threading.Event, liberar: threading.Event):
        super().__init__(roteiro)
        self.entrou, self.liberar = entrou, liberar

    def interpretar(self, texto, contexto):
        self.entrou.set()
        self.liberar.wait(10)
        return super().interpretar(texto, contexto)


def test_encerrar_durante_um_envio_espera_e_nao_perde_a_resposta(tmp_path, transporte_api):
    """I3: "Encerrar" no meio de uma chamada longa à LLM esperava? Fechava o TXT e o envio quebrava."""
    entrou, liberar = threading.Event(), threading.Event()
    roteiro = {FRONTIER: interp(veiculos=[veic("Frontier", "2008", pecas=["bronzina"])])}
    _config, fabrica = preparar({"GEMINI_API_KEY": "x", "CHATBOT_SAIDA": str(tmp_path)}, transporte=transporte_api,
                                interpretador=_InterpretadorLento(roteiro, entrou, liberar))
    sessao, historico = web.abrir(fabrica)
    _caixa, historico, sessao = web.enviar(IDENTIFICACAO, historico, sessao)
    resultados = {}
    envio = threading.Thread(target=lambda: resultados.update(envio=web.enviar(FRONTIER, historico, sessao)))
    envio.start()
    assert entrou.wait(5)
    fechamento = threading.Thread(target=lambda: resultados.update(fim=web.encerrar(historico, sessao)))
    fechamento.start()
    time.sleep(0.3)
    assert fechamento.is_alive()  # espera o envio terminar
    liberar.set()
    envio.join(10)
    fechamento.join(10)
    assert resultados["envio"][1][-1]["content"].startswith(M["M8"])
    [txt] = _txts(tmp_path)
    assert "Chatbot: O motor do seu veículo é um destes da lista?" in txt and "=== Pendências da sessão ===" in txt


def test_encerramento_automatico_nunca_levanta_erro(tmp_path, transporte_api, monkeypatch):
    """I3: um erro no delete_callback derrubava a limpeza de todas as sessões do Gradio."""
    sessao, _historico = web.abrir(_fabrica(tmp_path, transporte_api))
    monkeypatch.setattr(sessao.conversa, "encerrar", lambda: (_ for _ in ()).throw(RuntimeError("defeito")))
    web.encerrar_ao_sair(sessao)
    web.encerrar_ao_sair(sessao)  # e é idempotente


def test_html_digitado_aparece_como_texto(tmp_path, transporte_api):
    """I4: o Chatbot do Gradio renderiza HTML (sanitizado); um <img> externo fazia uma requisição para fora."""
    texto = '<b>oi</b> <img src="https://example.com/x.png">'
    sessao, historico = web.abrir(_fabrica(tmp_path, transporte_api, {texto: interp("saudacao")}))
    _caixa, historico, sessao = web.enviar(IDENTIFICACAO, historico, sessao)
    _caixa, historico, sessao = web.enviar(texto, historico, sessao)
    assert historico[-2]["content"] == '&lt;b&gt;oi&lt;/b&gt; &lt;img src="https://example.com/x.png"&gt;'


def test_quebra_de_linha_vira_espaco(tmp_path, transporte_api):
    """I5: Shift+Enter ou texto colado: as linhas não podem ficar coladas ("bronzinado Frontier2008")."""
    sessao, historico = web.abrir(_fabrica(tmp_path, transporte_api))
    _caixa, historico, sessao = web.enviar(IDENTIFICACAO, historico, sessao)
    _caixa, historico, sessao = web.enviar("bronzina do\nFrontier\r\n2008", historico, sessao)
    assert historico[-2]["content"] == FRONTIER and historico[-1]["content"].startswith(M["M8"])
