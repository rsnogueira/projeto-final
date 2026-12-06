"""Página web do chatbot (Gradio), no estilo WhatsApp: .venv\\Scripts\\python.exe -m chatbot_vendas.web

Com a API no ar e GEMINI_API_KEY no .env ou na sessão, abre em http://127.0.0.1:7860 (só neste computador; sem link público).
Cada aba do navegador tem a sua Conversa (a mesma do terminal) e o seu TXT, gravado quando a conversa é encerrada:
pelo botão "Encerrar conversa", ao digitar "sair", ao fechar ou recarregar a aba, por inatividade (30 minutos) ou
quando o servidor é parado.
"""

import os

os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"  # antes de importar o gradio: nenhuma telemetria sai daqui

import atexit  # noqa: E402
import html  # noqa: E402
import logging  # noqa: E402
import re  # noqa: E402
import sys  # noqa: E402
import threading  # noqa: E402
from collections.abc import Callable, Mapping  # noqa: E402

import gradio as gr  # noqa: E402

from chatbot_vendas.config import ler_ambiente  # noqa: E402
from chatbot_vendas.entrada import limpar_entrada  # noqa: E402
from chatbot_vendas.erros import ConfiguracaoInvalida, FalhaTecnica  # noqa: E402
from chatbot_vendas.fluxo import Conversa  # noqa: E402
from chatbot_vendas.mensagens import MENSAGENS  # noqa: E402
from chatbot_vendas.partida import preparar  # noqa: E402

TITULO = "Assistente de peças de motor"
ENDERECO = "127.0.0.1"
PORTA_PADRAO = 7860
INATIVIDADE_S = 30 * 60  # depois disso, a sessão é encerrada e o TXT é gravado
Historico = list[dict]
_log = logging.getLogger(__name__)

# Visual do WhatsApp: barra verde, fundo bege, balões do cliente em verde-claro e do chatbot em branco
CSS = """
#topo {background: #075E54; padding: 8px 12px; border-radius: 8px 8px 0 0; align-items: center;}
#topo, #topo * {color: #FFFFFF;}
#encerrar {background: transparent; border: 1px solid #FFFFFF; color: #FFFFFF; max-width: 180px;}
#historico {background: #ECE5DD;}
#historico .message-row.user-row .message, #historico .user {background: #DCF8C6 !important; color: #111B21 !important;}
#historico .message-row.bot-row .message, #historico .bot {background: #FFFFFF !important; color: #111B21 !important;}
#rodape {background: #F0F2F5; padding: 8px; border-radius: 0 0 8px 8px; align-items: center;}
#enviar {background: #25D366; border: none; color: #FFFFFF;}
"""


class SessaoWeb:
    """A conversa de uma aba. A trava serializa envio e encerramento (o botão "Encerrar", o fechamento da aba e a
    inatividade podem chegar no meio de uma chamada longa à LLM), e o encerramento acontece uma vez só."""

    def __init__(self, conversa: Conversa, aba: str | None = None) -> None:
        self.conversa = conversa
        self.aba = aba
        self.encerrada = False
        self._trava = threading.Lock()

    def responder(self, texto: str) -> list[str] | None:
        with self._trava:
            return None if self.encerrada else self.conversa.responder(texto)

    def encerrar(self) -> bool:
        """Grava o TXT; devolve False se já estava encerrada."""
        with self._trava:
            if self.encerrada:
                return False
            self.encerrada = True
            self.conversa.encerrar()
            return True


class Abas:
    """As sessões abertas, por aba (session_hash do Gradio): para encerrar ao fechar a aba e ao parar o servidor."""

    def __init__(self) -> None:
        self._sessoes: dict[str, SessaoWeb] = {}
        self._trava = threading.Lock()

    def registrar(self, sessao: SessaoWeb) -> None:
        if sessao.aba is not None:
            with self._trava:
                self._sessoes[sessao.aba] = sessao

    def fechar(self, aba: str) -> None:
        with self._trava:
            sessao = self._sessoes.pop(aba, None)
        _encerrar_sem_erro(sessao)

    def encerrar_todas(self) -> None:
        with self._trava:
            sessoes, self._sessoes = list(self._sessoes.values()), {}
        for sessao in sessoes:
            _encerrar_sem_erro(sessao)


ABAS = Abas()
atexit.register(ABAS.encerrar_todas)  # reserva: o main já encerra no finally


def _encerrar_sem_erro(sessao: SessaoWeb | None) -> None:
    """Encerramento automático (aba fechada, inatividade, servidor parado): nunca levanta erro, porque um erro aqui
    interromperia a limpeza das outras sessões do Gradio."""
    if sessao is None:
        return
    try:
        sessao.encerrar()
    except Exception:  # noqa: BLE001 (registrado no log; a conversa já não tem como responder)
        _log.exception("falha ao encerrar a sessão da aba %s", sessao.aba)


def _do_chatbot(mensagens: list[str]) -> Historico:
    return [{"role": "assistant", "content": _exibir(mensagem)} for mensagem in mensagens]


def _exibir(texto: str) -> str:
    """O Chatbot do Gradio renderiza HTML (sanitizado) mesmo sem Markdown: escapado, tudo aparece como texto."""
    return html.escape(texto, quote=False)


M43_EXIBIDA = _exibir(MENSAGENS["M43"])


def _texto(mensagem: dict) -> str:
    """O texto de uma mensagem do histórico: texto puro (o que este módulo monta) ou lista de partes (o que o Gradio
    devolve ao servidor, já normalizado)."""
    conteudo = mensagem.get("content")
    if isinstance(conteudo, str):
        return conteudo
    if isinstance(conteudo, list):
        return "".join(p.get("text", "") for p in conteudo if isinstance(p, dict) and p.get("type") == "text")
    return ""


def abrir(fabrica: Callable[[], Conversa], aba: str | None = None) -> tuple[SessaoWeb, Historico]:
    """Nova aba: uma Conversa nova, com as boas-vindas (M1 e M2), registrada para o encerramento automático."""
    sessao = SessaoWeb(fabrica(), aba)
    ABAS.registrar(sessao)
    return sessao, _do_chatbot(sessao.conversa.iniciar())


def encerrar(historico: Historico, sessao: SessaoWeb | None) -> tuple[Historico, None]:
    """Botão "Encerrar conversa" (ou "sair"): grava o TXT e mostra a M43. Já encerrada, nada muda."""
    if sessao is None or not sessao.encerrar():
        return historico, None
    return [*historico, *_do_chatbot([MENSAGENS["M43"]])], None


def encerrar_ao_sair(sessao: SessaoWeb | None) -> None:
    """delete_callback do estado da aba (inatividade): grava o TXT se ainda estiver aberto, sem nunca levantar erro."""
    if sessao is not None and sessao.aba is not None:
        ABAS.fechar(sessao.aba)
    _encerrar_sem_erro(sessao)


def enviar(texto: str, historico: Historico, sessao: SessaoWeb | None) -> tuple[str, Historico, SessaoWeb | None]:
    """Uma mensagem do cliente: entra no histórico, e as respostas do chatbot logo abaixo. Devolve a caixa vazia.

    Quebras de linha (Shift+Enter, texto colado) viram espaço antes da limpeza, que as apagaria e colaria as palavras."""
    limpo = limpar_entrada(re.sub(r"[\r\n]+", " ", texto or "")).strip()
    if not limpo:
        return "", historico, sessao
    if sessao is None or sessao.encerrada:  # encerrada (ou expirada por inatividade): avisa uma vez com a M43
        if historico and _texto(historico[-1]) == M43_EXIBIDA:
            return "", historico, None
        return "", [*historico, {"role": "user", "content": _exibir(limpo)}, *_do_chatbot([MENSAGENS["M43"]])], None
    historico = [*historico, {"role": "user", "content": _exibir(limpo)}]
    if limpo.lower() == "sair":
        historico, sessao = encerrar(historico, sessao)
        return "", historico, sessao
    respostas = sessao.responder(limpo)
    if respostas is None:  # encerrada por outro evento enquanto esperava a vez
        return "", [*historico, *_do_chatbot([MENSAGENS["M43"]])], None
    return "", [*historico, *_do_chatbot(respostas)], sessao


def _componentes_ativos(sessao: SessaoWeb | None) -> tuple:
    ativa = sessao is not None
    return (gr.Textbox(interactive=ativa), gr.Button(interactive=ativa), gr.Button(interactive=ativa))


def criar_interface(fabrica: Callable[[], Conversa]) -> gr.Blocks:
    with gr.Blocks(title=TITULO, analytics_enabled=False) as pagina:
        sessao = gr.State(None, time_to_live=INATIVIDADE_S, delete_callback=encerrar_ao_sair)
        with gr.Row(elem_id="topo"):
            gr.HTML(f"<b>{TITULO}</b>")
            botao_encerrar = gr.Button("Encerrar conversa", size="sm", scale=0, interactive=False, elem_id="encerrar")
        historico = gr.Chatbot(value=[], show_label=False, render_markdown=False, sanitize_html=True,
                               line_breaks=True, layout="bubble", height=520, autoscroll=True, elem_id="historico")
        with gr.Row(elem_id="rodape"):
            caixa = gr.Textbox(placeholder="Digite uma mensagem", show_label=False, container=False, scale=8,
                               max_lines=4, autofocus=True, interactive=False, elem_id="caixa")
            botao_enviar = gr.Button("Enviar", variant="primary", scale=1, interactive=False, elem_id="enviar")

        def ao_abrir(request: gr.Request):
            nova, mensagens = abrir(fabrica, request.session_hash)
            return (nova, mensagens, *_componentes_ativos(nova))

        def ao_fechar(request: gr.Request):  # aba fechada ou recarregada: encerra na hora (o estado só sai em 1 h)
            ABAS.fechar(request.session_hash)

        def ao_enviar(texto, mensagens, atual):
            limpa, mensagens, atual = enviar(texto, mensagens, atual)
            _caixa, enviar_novo, encerrar_novo = _componentes_ativos(atual)
            return gr.Textbox(value=limpa, interactive=atual is not None), mensagens, atual, enviar_novo, encerrar_novo

        def ao_encerrar(mensagens, atual):
            mensagens, atual = encerrar(mensagens, atual)
            return (mensagens, atual, *_componentes_ativos(atual))

        componentes = [caixa, botao_enviar, botao_encerrar]
        saidas_envio = [caixa, historico, sessao, botao_enviar, botao_encerrar]
        botao_enviar.click(ao_enviar, [caixa, historico, sessao], saidas_envio)
        caixa.submit(ao_enviar, [caixa, historico, sessao], saidas_envio)
        botao_encerrar.click(ao_encerrar, [historico, sessao], [historico, sessao, *componentes])
        pagina.load(ao_abrir, outputs=[sessao, historico, *componentes])
        pagina.unload(ao_fechar)
    return pagina


def parametros_de_lancamento(ambiente: Mapping[str, str]) -> dict:
    """Só neste computador (127.0.0.1), sem link público; tema com fontes do sistema (nada carregado da internet)."""
    bruto = (ambiente.get("CHATBOT_WEB_PORTA") or str(PORTA_PADRAO)).strip()
    if not bruto.isdigit() or not 1 <= int(bruto) <= 65535:
        raise ConfiguracaoInvalida(f"CHATBOT_WEB_PORTA precisa ser um número de 1 a 65535; recebido: {bruto!r}")
    fontes = ["system-ui", "Segoe UI", "Arial", "sans-serif"]
    tema = gr.themes.Default(primary_hue="green", font=fontes, font_mono=["Consolas", "monospace"])
    return {"server_name": ENDERECO, "server_port": int(bruto), "share": False, "inbrowser": False,
            "theme": tema, "css": CSS}


def main(ambiente: Mapping[str, str] | None = None) -> int:
    """Sem `ambiente`, usa as variáveis da sessão completadas pelo .env da raiz do projeto."""
    if ambiente is None:
        ambiente = ler_ambiente(os.environ)
    try:
        _config, fabrica = preparar(ambiente)
        parametros = parametros_de_lancamento(ambiente)
    except (ConfiguracaoInvalida, FalhaTecnica) as erro:
        print(erro)
        return 1
    print(f"Chatbot web em http://{ENDERECO}:{parametros['server_port']} (Ctrl+C para encerrar)")
    try:
        criar_interface(fabrica).queue().launch(**parametros)
    except KeyboardInterrupt:
        pass
    finally:  # servidor parado: as conversas ainda abertas gravam o TXT com as pendências
        ABAS.encerrar_todas()
    return 0


if __name__ == "__main__":
    sys.exit(main())
