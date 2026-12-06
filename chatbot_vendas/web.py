"""Página web do chatbot (Gradio), no estilo WhatsApp: .venv\\Scripts\\python.exe -m chatbot_vendas.web

Com a API no ar e GEMINI_API_KEY definida, abre em http://127.0.0.1:7860 (só neste computador; sem link público).
Cada aba do navegador tem a sua Conversa (a mesma do terminal) e o seu TXT, gravado quando a conversa é encerrada:
pelo botão "Encerrar conversa", ao digitar "sair" ou quando a aba é fechada ou fica inativa por 30 minutos.
"""

import os

os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"  # antes de importar o gradio: nenhuma telemetria sai daqui

import sys  # noqa: E402
from collections.abc import Callable, Mapping  # noqa: E402

import gradio as gr  # noqa: E402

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


def _do_chatbot(mensagens: list[str]) -> Historico:
    return [{"role": "assistant", "content": mensagem} for mensagem in mensagens]


def abrir(fabrica: Callable[[], Conversa]) -> tuple[Conversa, Historico]:
    """Nova aba: uma Conversa nova, com as boas-vindas (M1 e M2)."""
    conversa = fabrica()
    return conversa, _do_chatbot(conversa.iniciar())


def encerrar(historico: Historico, conversa: Conversa | None) -> tuple[Historico, None]:
    """Botão "Encerrar conversa" (ou "sair"): grava o TXT e mostra a M43. Já encerrada, nada muda."""
    if conversa is None:
        return historico, None
    conversa.encerrar()
    return [*historico, *_do_chatbot([MENSAGENS["M43"]])], None


def encerrar_ao_sair(conversa: Conversa | None) -> None:
    """delete_callback do estado da aba: a aba foi fechada ou ficou inativa; grava o TXT se ainda estiver aberto."""
    if conversa is not None:
        conversa.encerrar()


def enviar(texto: str, historico: Historico, conversa: Conversa | None) -> tuple[str, Historico, Conversa | None]:
    """Uma mensagem do cliente: entra no histórico, e as respostas do chatbot logo abaixo. Devolve a caixa vazia."""
    limpo = limpar_entrada(texto or "")
    if conversa is None or not limpo.strip():
        return "", historico, conversa
    historico = [*historico, {"role": "user", "content": limpo}]
    if limpo.strip().lower() == "sair":
        historico, conversa = encerrar(historico, conversa)
        return "", historico, conversa
    return "", [*historico, *_do_chatbot(conversa.responder(limpo))], conversa


def _componentes_ativos(conversa: Conversa | None) -> tuple:
    ativa = conversa is not None
    return (gr.Textbox(interactive=ativa), gr.Button(interactive=ativa), gr.Button(interactive=ativa))


def criar_interface(fabrica: Callable[[], Conversa]) -> gr.Blocks:
    with gr.Blocks(title=TITULO, analytics_enabled=False) as pagina:
        conversa = gr.State(None, time_to_live=INATIVIDADE_S, delete_callback=encerrar_ao_sair)
        with gr.Row(elem_id="topo"):
            gr.HTML(f"<b>{TITULO}</b>")
            botao_encerrar = gr.Button("Encerrar conversa", size="sm", scale=0, elem_id="encerrar")
        historico = gr.Chatbot(value=[], show_label=False, render_markdown=False, sanitize_html=True,
                               line_breaks=True, layout="bubble", height=520, autoscroll=True, elem_id="historico")
        with gr.Row(elem_id="rodape"):
            caixa = gr.Textbox(placeholder="Digite uma mensagem", show_label=False, container=False, scale=8,
                               max_lines=4, autofocus=True, elem_id="caixa")
            botao_enviar = gr.Button("Enviar", variant="primary", scale=1, elem_id="enviar")

        def ao_enviar(texto, mensagens, atual):
            limpa, mensagens, atual = enviar(texto, mensagens, atual)
            _caixa, enviar_novo, encerrar_novo = _componentes_ativos(atual)
            return gr.Textbox(value=limpa, interactive=atual is not None), mensagens, atual, enviar_novo, encerrar_novo

        def ao_encerrar(mensagens, atual):
            mensagens, atual = encerrar(mensagens, atual)
            return (mensagens, atual, *_componentes_ativos(atual))

        saidas_envio = [caixa, historico, conversa, botao_enviar, botao_encerrar]
        botao_enviar.click(ao_enviar, [caixa, historico, conversa], saidas_envio)
        caixa.submit(ao_enviar, [caixa, historico, conversa], saidas_envio)
        botao_encerrar.click(ao_encerrar, [historico, conversa], [historico, conversa, caixa, botao_enviar,
                                                                    botao_encerrar])
        pagina.load(lambda: abrir(fabrica), outputs=[conversa, historico])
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


def main(ambiente: Mapping[str, str] = os.environ) -> int:
    try:
        _config, fabrica = preparar(ambiente)
        parametros = parametros_de_lancamento(ambiente)
    except (ConfiguracaoInvalida, FalhaTecnica) as erro:
        print(erro)
        return 1
    print(f"Chatbot web em http://{ENDERECO}:{parametros['server_port']} (Ctrl+C para encerrar)")
    criar_interface(fabrica).queue().launch(**parametros)
    return 0


if __name__ == "__main__":
    sys.exit(main())
