"""InterpretadorGemini com um cliente falso (sem rede): saída estruturada, falhas e configuração enviada."""

from types import SimpleNamespace

import pytest

from chatbot_vendas.erros import FalhaTecnica
from chatbot_vendas.interpretacao import PROMPT_SISTEMA, Interpretacao, InterpretadorGemini, PecaPedida, VeiculoPedido

CHAVE = "segredo-123"


def _interpretacao() -> Interpretacao:
    return Interpretacao(compreensivel=True, intencao="pedido", perguntas=[],
                         veiculos=[VeiculoPedido(modelo="Frontier", ano="2008", motorizacao=None, combustivel=None,
                                                 pecas=[PecaPedida(nome="bronzina", quantidade=None)])],
                         pecas_gerais=[])


class _Modelos:
    def __init__(self, resposta=None, erro: Exception | None = None):
        self.resposta, self.erro, self.chamadas = resposta, erro, []

    def generate_content(self, **kwargs):
        self.chamadas.append(kwargs)
        if self.erro:
            raise self.erro
        return self.resposta


def _interpretador(modelos: _Modelos) -> InterpretadorGemini:
    return InterpretadorGemini(CHAVE, "modelo-x", cliente=SimpleNamespace(models=modelos))


def test_parsed_devolvido():
    esperado = _interpretacao()
    modelos = _Modelos(SimpleNamespace(parsed=esperado, text=None))
    assert _interpretador(modelos).interpretar("bronzina do Frontier 2008", "estado=LIVRE") == esperado


def test_texto_json_quando_parsed_none():
    esperado = _interpretacao()
    modelos = _Modelos(SimpleNamespace(parsed=None, text=esperado.model_dump_json()))
    assert _interpretador(modelos).interpretar("bronzina do Frontier 2008", "estado=LIVRE") == esperado


def test_json_invalido_vira_falha():
    with pytest.raises(FalhaTecnica):
        _interpretador(_Modelos(SimpleNamespace(parsed=None, text="isto não é json"))).interpretar("x", "estado=LIVRE")


def test_excecao_do_sdk_vira_falha_sem_chave():
    modelos = _Modelos(erro=RuntimeError(f"erro na URL ...?key={CHAVE}"))
    with pytest.raises(FalhaTecnica) as erro:
        _interpretador(modelos).interpretar("x", "estado=LIVRE")
    assert CHAVE not in str(erro.value)


def test_config_enviada():
    modelos = _Modelos(SimpleNamespace(parsed=_interpretacao(), text=None))
    _interpretador(modelos).interpretar("bronzina do Frontier 2008", "estado=LIVRE; dados={}")
    chamada = modelos.chamadas[0]
    assert chamada["model"] == "modelo-x"
    assert "estado=LIVRE; dados={}" in chamada["contents"] and "bronzina do Frontier 2008" in chamada["contents"]
    config = chamada["config"]
    assert config.temperature == 0
    assert config.response_schema is Interpretacao
    assert config.response_mime_type == "application/json"
    assert config.system_instruction == PROMPT_SISTEMA


def test_cliente_real_com_tempo_limite(monkeypatch):
    from google import genai

    recebidos = {}

    class ClienteFalso:
        def __init__(self, **kwargs):
            recebidos.update(kwargs)
            self.models = None

    monkeypatch.setattr(genai, "Client", ClienteFalso)
    InterpretadorGemini(CHAVE, "modelo-x")
    assert recebidos["api_key"] == CHAVE
    assert recebidos["http_options"].timeout == 20_000


def test_cliente_real_repete_falhas_passageiras(monkeypatch):
    """A biblioteca só repete chamadas com retry_options; sem isso, um 503 passageiro já vira M22."""
    from google import genai

    recebidos = {}

    class ClienteFalso:
        def __init__(self, **kwargs):
            recebidos.update(kwargs)
            self.models = None

    monkeypatch.setattr(genai, "Client", ClienteFalso)
    InterpretadorGemini(CHAVE, "modelo-x")
    repeticao = recebidos["http_options"].retry_options
    assert repeticao.attempts == 3
    assert (repeticao.initial_delay, repeticao.max_delay) == (1.0, 8.0)
    assert sorted(repeticao.http_status_codes) == [408, 429, 500, 502, 503, 504]


def test_falha_traz_codigo_e_status_sem_a_chave():
    from google.genai import errors

    erro = errors.ServerError(503, {"error": {"code": 503, "status": "UNAVAILABLE",
                                              "message": f"overloaded ?key={CHAVE}"}})
    with pytest.raises(FalhaTecnica) as falha:
        _interpretador(_Modelos(erro=erro)).interpretar("x", "estado=LIVRE")
    assert str(falha.value) == "falha na chamada ao Gemini (ServerError 503 UNAVAILABLE)"
    assert CHAVE not in str(falha.value)


def test_esquema_e_prompt_pedem_a_quantidade_por_peca():
    esquema = Interpretacao.model_json_schema()
    assert set(esquema["$defs"]["PecaPedida"]["properties"]) == {"nome", "quantidade"}
    assert '"2 bronzinas" → nome "bronzinas", quantidade "2"' in PROMPT_SISTEMA
