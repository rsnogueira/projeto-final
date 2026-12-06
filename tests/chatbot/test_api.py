"""Cliente da API v1: parâmetros, erros e o transporte urllib (contra um servidor local de teste)."""

import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

import pytest

from chatbot_vendas.api import ClienteApi, transporte_urllib
from chatbot_vendas.erros import FalhaTecnica


@pytest.mark.base_real
def test_motorizacoes_frontier_2008(transporte_api):
    resposta = ClienteApi(transporte_api).motorizacoes("frontier", 2008)
    assert resposta["dados"]["identificado"] is False
    assert len(resposta["dados"]["candidatos"]) == 6


def test_parametros_none_nao_enviados():
    recebidos = []

    def transporte(caminho, parametros):
        recebidos.append((caminho, dict(parametros)))
        return 200, {"dados": None}

    ClienteApi(transporte).motorizacoes("frontier", 2008)
    ClienteApi(transporte).motorizacoes("frontier", 2008, fabricante="NISSAN", combustivel="DIESEL")
    assert recebidos == [
        ("/v1/veiculos/motorizacoes", {"modelo": "frontier", "ano": 2008}),
        ("/v1/veiculos/motorizacoes", {"modelo": "frontier", "ano": 2008, "fabricante": "NISSAN", "combustivel": "DIESEL"}),
    ]


def test_status_de_erro_vira_falha():
    for status in (422, 500):
        with pytest.raises(FalhaTecnica):
            ClienteApi(lambda caminho, parametros, s=status: (s, {})).saude()


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802 (nome exigido pela stdlib)
        url = urlparse(self.path)
        if url.path == "/invalido":
            corpo = b"isto nao e json"
        else:
            corpo = json.dumps({"caminho": url.path, "query": parse_qs(url.query)}, ensure_ascii=False).encode("utf-8")
        self.send_response(404 if url.path == "/ausente" else 200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *args):
        pass


@pytest.fixture
def servidor_local():
    servidor = HTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=servidor.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{servidor.server_port}"
    servidor.shutdown()
    servidor.server_close()


def test_urllib_servidor_local(servidor_local):
    status, corpo = transporte_urllib(servidor_local)("/v1/veiculos", {"modelo": "rural willys", "ano": 2000})
    assert status == 200
    assert corpo == {"caminho": "/v1/veiculos", "query": {"modelo": ["rural willys"], "ano": ["2000"]}}


def test_urllib_status_de_erro_devolvido(servidor_local):
    status, _ = transporte_urllib(servidor_local)("/ausente", {})
    assert status == 404


def test_urllib_json_invalido_vira_falha(servidor_local):
    with pytest.raises(FalhaTecnica):
        transporte_urllib(servidor_local)("/invalido", {})


def test_urllib_conexao_recusada_vira_falha():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        porta = s.getsockname()[1]
    with pytest.raises(FalhaTecnica):
        transporte_urllib(f"http://127.0.0.1:{porta}", tempo_limite=2)("/v1/saude", {})


# --- POST (fase realizar_pedido) ------------------------------------------------------------------------------

def test_pecas_faz_post_com_os_codigos():
    recebidos = []

    def transporte(caminho, parametros, corpo=None):
        recebidos.append((caminho, dict(parametros), corpo))
        return 200, {"dados": []}

    ClienteApi(transporte).pecas([34568, 34569])
    ClienteApi(transporte).saude()
    assert recebidos == [("/v1/veiculos/pecas", {}, {"codigos_aplicacao": [34568, 34569]}),
                         ("/v1/saude", {}, None)]


def test_pecas_status_de_erro_vira_falha():
    with pytest.raises(FalhaTecnica):
        ClienteApi(lambda caminho, parametros, corpo=None: (404, {"detail": "x"})).pecas([1])


class _HandlerPost(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802 (nome exigido pela stdlib)
        bruto = self.rfile.read(int(self.headers["Content-Length"]))
        corpo = json.dumps({"metodo": "POST", "tipo": self.headers["Content-Type"],
                            "corpo": json.loads(bruto.decode("utf-8"))}, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *args):
        pass


def test_urllib_post_envia_json():
    servidor = HTTPServer(("127.0.0.1", 0), _HandlerPost)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        status, corpo = transporte_urllib(f"http://127.0.0.1:{servidor.server_port}")(
            "/v1/veiculos/pecas", {}, {"codigos_aplicacao": [34568], "texto": "válvula"})
    finally:
        servidor.shutdown()
        servidor.server_close()
    assert status == 200
    assert corpo == {"metodo": "POST", "tipo": "application/json; charset=utf-8",
                     "corpo": {"codigos_aplicacao": [34568], "texto": "válvula"}}


@pytest.mark.base_real
def test_pecas_do_livina_pela_api(transporte_api):
    resposta = ClienteApi(transporte_api).pecas([15568])
    assert len(resposta["dados"]) == 6  # as 12 sem preço ficam fora (regra de 2026-12-06)
    assert transporte_api.chamadas[-1] == ("/v1/veiculos/pecas", {"codigos_aplicacao": [15568]})
